"""Solve a Motor-CAD steady-state thermal matrix export with NumPy."""

import argparse
import csv
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np


DEFAULT_EXPORT = Path(__file__).resolve().parent / "Basic_Model/MatrixExportData/Basic_Model.rmf"
FREE_TEMPERATURE_C = -10_000_000.0
# Open-resistance markers found in this Motor-CAD export.
OPEN_RESISTANCES = (1_000_000_000.0, 2_000_000_000.0, 3_000_000_000.0)
AMBIENT_NODE_ID = 0
NODE_LABEL = re.compile(r"(\d+)\s+\((.+)\)")


@dataclass
class ThermalNetwork:
    nodes: dict
    groups: dict
    resistance: np.ndarray
    capacitance: np.ndarray
    power: np.ndarray
    fixed_temperature: np.ndarray


@dataclass
class SteadyState:
    temperature: np.ndarray
    fixed: np.ndarray
    inactive: np.ndarray
    residual: np.ndarray
    boundary_removal: np.ndarray
    directional_removal: float


def read_export(path):
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    match = re.match(r"Number of nodes\s*=\s*(\d+)", lines[1]) if len(lines) > 1 else None
    if match is None:
        raise ValueError(f"{path.name} is missing the node count header")
    return int(match[1]), [line.strip() for line in lines[2:] if line.strip()]


def split_fields(line):
    return [field.strip() for field in line.removesuffix(";").split(";")]


def parse_node(label):
    match = NODE_LABEL.fullmatch(label)
    if match is None:
        raise ValueError(f"Invalid Motor-CAD node label {label!r}")
    return int(match[1]), match[2]


def load_network(rmf):
    count, lines = read_export(rmf)
    header, *rows = map(split_fields, lines)
    if header[0] != "Node":
        raise ValueError(f"{rmf.name} is missing the semicolon-delimited Node header")
    columns = list(map(parse_node, header[1:]))
    nodes = dict(columns)
    if not nodes or len(columns) != len(nodes):
        raise ValueError("Resistance matrix must have unique node IDs")
    # This export counts non-ambient nodes in the header but includes Ambient in RMF/TMF/NMF.
    if count != len(nodes) and not (AMBIENT_NODE_ID in nodes and count + 1 == len(nodes)):
        raise ValueError(f"Resistance matrix header declares {count} nodes, found {len(nodes)}")

    def checked_node(label):
        node_id, name = parse_node(label)
        if nodes.get(node_id) != name:
            raise ValueError(f"Node label {label!r} does not match the resistance matrix header")
        return node_id

    def check_ids(records, extension, allow_missing_ambient=False):
        missing = nodes.keys() - records.keys()
        if allow_missing_ambient:
            missing.discard(AMBIENT_NODE_ID)
        if missing:
            raise ValueError(f"{extension} is missing node IDs {sorted(missing)}")

    resistance_rows = {}
    for label, *values in rows:
        node_id = checked_node(label)
        if node_id in resistance_rows or len(values) != len(nodes):
            raise ValueError(f"Invalid or duplicate resistance row for node {node_id}")
        resistance_rows[node_id] = values
    check_ids(resistance_rows, ".rmf")
    resistance = np.array([resistance_rows[node_id] for node_id in nodes], dtype=float)

    def read_companion(extension):
        related_count, records = read_export(rmf.with_suffix(extension))
        valid_counts = {len(nodes)}
        if AMBIENT_NODE_ID in nodes:
            valid_counts.add(len(nodes) - 1)
        if related_count not in valid_counts:
            raise ValueError(f"Unexpected node count {related_count} in {extension}")
        return records

    def vector(extension, allow_missing_ambient=False):
        values = {}
        for label, value in map(split_fields, read_companion(extension)):
            node_id = checked_node(label)
            if node_id in values:
                raise ValueError(f"Duplicate node {node_id} in {extension}")
            values[node_id] = float(value)
        check_ids(values, extension, allow_missing_ambient)
        return np.array([values.get(node_id, 0.0) for node_id in nodes])

    groups = {}
    group = None
    for line in read_companion(".nmf"):
        if line.startswith("[") and line.endswith("]"):
            group = line[1:-1]
        else:
            node_id = checked_node(line)
            if not group or node_id in groups:
                raise ValueError(f"Missing or duplicate group for node {node_id}")
            groups[node_id] = group
    check_ids(groups, ".nmf", allow_missing_ambient=True)

    capacitance = vector(".cmf", allow_missing_ambient=True)
    power = vector(".pmf", allow_missing_ambient=True)
    fixed_temperature = vector(".tmf")
    if not all(np.isfinite(x).all() for x in (resistance, capacitance, power, fixed_temperature)):
        raise ValueError("Motor-CAD exports must contain finite numeric entries")
    return ThermalNetwork(nodes, groups, resistance, capacitance, power, fixed_temperature)


def assemble_conductance(resistance):
    diagonal = np.eye(len(resistance), dtype=bool)
    if np.any(resistance[diagonal] != 0):
        raise ValueError("The resistance matrix diagonal must be zero")
    if np.any((resistance == 0) & ~diagonal):
        raise ValueError("Off-diagonal zero resistance is ambiguous in this export format")
    connected = ~diagonal & ~np.isin(resistance, OPEN_RESISTANCES)
    branch = np.divide(1.0, resistance, out=np.zeros_like(resistance), where=connected)
    # Row i defines the signed exchanges entering node i's own balance.
    conductance = np.diag(branch.sum(axis=1)) - branch
    return branch, conductance


def solve_steady_state(network):
    branch, conductance = assemble_conductance(network.resistance)
    fixed = network.fixed_temperature != FREE_TEMPERATURE_C
    connected = np.any(branch != 0, axis=0) | np.any(branch != 0, axis=1)
    inactive = ~fixed & ~connected
    node_ids = np.array(list(network.nodes))
    if np.any(inactive & (network.power != 0)):
        powered = node_ids[inactive & (network.power != 0)].tolist()
        raise ValueError(f"Isolated heat sources have no steady state, node IDs {powered}")

    free = ~fixed & ~inactive
    # Follow each row's dependencies to confirm the free nodes have a temperature anchor.
    anchored = fixed.copy()
    while True:
        expanded = anchored | np.any((branch != 0) & anchored[None, :], axis=1)
        if np.array_equal(expanded, anchored):
            break
        anchored = expanded
    if np.any(free & ~anchored):
        floating = node_ids[free & ~anchored].tolist()
        raise ValueError(f"No temperature boundary reached from node IDs {floating}")

    temperature = np.full(len(fixed), np.nan)
    temperature[fixed] = network.fixed_temperature[fixed]
    if np.any(free):
        rhs = network.power[free] - conductance[np.ix_(free, fixed)] @ temperature[fixed]
        temperature[free] = np.linalg.solve(conductance[np.ix_(free, free)], rhs)

    # Evaluate the energy balance from individual branch exchanges in watts.
    known = np.where(inactive, 0.0, temperature)
    delta = known[:, None] - known[None, :]
    exchange = branch * delta
    net_exchange = exchange.sum(axis=1)
    residual = np.full(len(fixed), np.nan)
    residual[free] = net_exchange[free] - network.power[free]
    boundary_removal = np.full(len(fixed), np.nan)
    boundary_removal[fixed] = network.power[fixed] - net_exchange[fixed]
    directional_removal = float(np.sum(np.triu((branch - branch.T) * delta, k=1)))
    return SteadyState(temperature, fixed, inactive, residual, boundary_removal, directional_removal)


def read_reference(path, nodes):
    values = {}
    with path.open(newline="", encoding="utf-8-sig") as file:
        rows = csv.DictReader(file)
        if not {"node_id", "temperature_c"}.issubset(rows.fieldnames or ()):
            raise ValueError("Reference CSV requires node_id and temperature_c columns")
        for row in rows:
            node_id = int(row["node_id"])
            temperature = float(row["temperature_c"])
            if node_id not in nodes or node_id in values or not np.isfinite(temperature):
                raise ValueError(f"Invalid or duplicate reference for node {node_id}")
            if row.get("node_name") and row["node_name"] != nodes[node_id]:
                raise ValueError(f"Reference node name does not match node {node_id}")
            values[node_id] = temperature
    return np.array([values.get(node_id, np.nan) for node_id in nodes])


def write_results(path, network, result, reference):
    def cell(value):
        return float(value) if np.isfinite(value) else ""

    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow([
            "node_id", "node_name", "group", "status", "temperature_c", "power_w",
            "capacitance_j_per_k", "fixed_temperature_c", "residual_w", "boundary_removal_w",
            "motorcad_temperature_c", "error_c",
        ])
        for i, (node_id, name) in enumerate(network.nodes.items()):
            status = "fixed" if result.fixed[i] else "inactive" if result.inactive[i] else "solved"
            writer.writerow([
                node_id, name, network.groups.get(node_id, ""), status, cell(result.temperature[i]),
                network.power[i], network.capacitance[i],
                result.temperature[i] if result.fixed[i] else "", cell(result.residual[i]),
                cell(result.boundary_removal[i]), cell(reference[i]),
                cell(result.temperature[i] - reference[i]),
            ])


def print_summary(network, result, reference):
    free = np.isfinite(result.residual)
    print(f"Nodes: {len(network.nodes)} total, {free.sum()} solved, "
          f"{result.fixed.sum()} fixed, {result.inactive.sum()} inactive")
    if np.any(free):
        residual = result.residual[free]
        print(f"Free-node residual: max {np.max(np.abs(residual)):.6g} W, "
              f"RMS {np.sqrt(np.mean(residual**2)):.6g} W")
    boundary = np.nansum(result.boundary_removal)
    power = network.power.sum()
    directional = result.directional_removal
    print(f"Heat balance: {power:.9f} W generated, {boundary:.9f} W at fixed nodes, "
          f"{directional:.9f} W via directional links, "
          f"closure {power - boundary - directional:.6g} W")

    error = result.temperature - reference
    paired = np.isfinite(error)
    for name, mask in (("All paired nodes", paired), ("Paired solved nodes", paired & free)):
        if np.any(mask):
            e = error[mask]
            print(f"{name} ({len(e)}): MAE {np.mean(np.abs(e)):.9g} C, "
                  f"RMSE {np.sqrt(np.mean(e**2)):.9g} C, max {np.max(np.abs(e)):.9g} C")
    if np.any(paired):
        nodes = list(network.nodes.items())
        indices = np.flatnonzero(paired)
        order = np.argsort(-np.abs(error[indices]), kind="stable")
        print("Largest absolute errors (Python minus Motor-CAD):")
        for i in indices[order[:5]]:
            node_id, name = nodes[i]
            print(f"  {node_id:4d}  {name:<28} {error[i]:+.9g} C")
    else:
        print("No comparable reference temperatures supplied.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rmf", nargs="?", type=Path, default=DEFAULT_EXPORT,
                        help="resistance file with .cmf/.pmf/.tmf/.nmf companions")
    parser.add_argument("--reference", type=Path, help="optional CSV of Motor-CAD node temperatures")
    parser.add_argument("--output", type=Path, default=Path("lptn_temperatures.csv"))
    args = parser.parse_args()
    if args.rmf.suffix.lower() != ".rmf" or args.output.suffix.lower() != ".csv":
        parser.error("Expected an .rmf input and a .csv output")
    output = args.output.resolve()
    inputs = [args.rmf.with_suffix(ext) for ext in (".rmf", ".cmf", ".pmf", ".tmf", ".nmf")]
    if args.reference:
        inputs.append(args.reference)
    if any(output == path.resolve() or (output.exists() and path.exists() and output.samefile(path))
           for path in inputs):
        parser.error("Output CSV must be different from all input files")

    try:
        network = load_network(args.rmf)
        result = solve_steady_state(network)
        reference = (read_reference(args.reference, network.nodes) if args.reference
                     else np.full(len(network.nodes), np.nan))
        write_results(output, network, result, reference)
    except (OSError, ValueError, np.linalg.LinAlgError) as error:
        parser.exit(1, f"Error: {error}\n")
    print_summary(network, result, reference)
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
