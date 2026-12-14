"""Independent steady-state LPTN for the Basic_Model inner-rotor SPMSM."""

import argparse
import csv
from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parent
SIGMA = 5.670374419e-8
KELVIN = 273.15


@dataclass
class Branch:
    start: str
    end: str
    mechanism: str
    equation: str
    resistance_k_w: float
    inputs_si: dict
    directed: bool = False


def read_motor(path):
    with path.open(encoding="utf-8") as stream:
        data = json.load(stream)
    return {
        name: {key: entry["value"] for key, entry in section.items()}
        for name, section in data.items() if isinstance(section, dict)
    }


def ring(inner, outer):
    return math.pi * (outer**2 - inner**2)


def axial(length, area, conductivity):
    return length / (conductivity * area)


def radial(inner, outer, length, conductivity, coverage=1.0):
    return math.log(outer / inner) / (2 * math.pi * length * conductivity * coverage)


def laminate(steel, interlayer, fraction):
    return fraction * steel + (1 - fraction) * interlayer, 1 / (
        fraction / steel + (1 - fraction) / interlayer
    )


def composite_2d(matrix, inclusion, fraction):
    contrast = (inclusion - matrix) / (inclusion + matrix)
    return matrix * (1 + fraction * contrast) / (1 - fraction * contrast)


def air(temp_c, operating, assumptions):
    kelvin = temp_c + KELVIN
    mu = 1.716e-5 * (kelvin / 273.15)**1.5 * (273.15 + 110.4) / (kelvin + 110.4)
    density = operating["pressure"] / (assumptions["air_r"] * kelvin)
    pr = assumptions["air_pr"]
    return mu * assumptions["air_cp"] / pr, mu / density, pr


def water(temp, jacket):
    properties = {}
    for name in ("density", "heat_capacity", "viscosity", "conductivity"):
        points = np.array(jacket[name])
        if not points[0, 0] <= temp <= points[-1, 0]:
            raise ValueError(f"Coolant temperature {temp:.2f} C is outside the {name} table")
        properties[name] = float(np.interp(temp, points[:, 0], points[:, 1]))
    return properties


def jacket_nusselt(re, pr, dh, length, aspect):
    if re > 1e6 or not 0.5 <= pr <= 2000:
        raise ValueError(f"Jacket conditions outside correlation range: Re={re:g}, Pr={pr:g}")
    if re >= 3000:
        friction = (0.790 * math.log(re) - 1.64)**-2
        return (friction / 8) * (re - 1000) * pr / (
            1 + 12.7 * math.sqrt(friction / 8) * (pr**(2/3) - 1)
        )
    graetz = dh / length * re * pr
    laminar = 7.49 - 17.02 * aspect + 22.43 * aspect**2 - 9.94 * aspect**3
    laminar += 0.065 * graetz / (1 + 0.04 * graetz**(2/3))
    if re <= 2300:
        return laminar
    turbulent = jacket_nusselt(3000, pr, dh, length, aspect)
    blend = (re - 2300) / 700
    return (1 - blend) * laminar + blend * turbulent


def powers(data):
    p, geo, w, a = (data[key] for key in ("loss", "geometry", "winding", "assumptions"))
    if data["operating"]["speed"] != p["reference_speed"]:
        raise ValueError("Supply operating-point losses at the requested speed")
    active = 2 * geo["stator_length"] / (
        2 * geo["stator_length"] + w["end_turn_length_both_ends"]
    )
    front_fraction = a["end_same_copper_length_fraction"]
    end = p["copper"] * (1 - active)
    return {
        "stator_yoke": p["stator_yoke"], "stator_tooth": p["stator_tooth"],
        "active_winding": p["copper"] * active, "end_winding_front": end * front_fraction,
        "end_winding_rear": end * (1 - front_fraction), "magnet": p["magnet"],
        "rotor_yoke": p["rotor_yoke"], "bearing_front": p["bearing_front"],
        "bearing_rear": p["bearing_rear"], "end_air_front": p["windage"] / 2,
        "end_air_rear": p["windage"] / 2,
    }


def build_network(data, t):
    g, w, m, gaps, j, o, a = (data[key] for key in (
        "geometry", "winding", "material", "interfaces", "jacket", "operating", "assumptions"
    ))
    branches = []

    def add(start, end, mechanism, equation, resistance, details, directed=False):
        if not math.isfinite(resistance) or resistance <= 0:
            raise ValueError(f"Nonpositive resistance on {start} to {end}: {resistance:g} K/W")
        branches.append(Branch(start, end, mechanism, equation, resistance, details, directed))

    def film(start, end, mechanism, h, area, **details):
        add(start, end, mechanism, "R=1/(h*A)", 1 / (h * area),
            dict(h=h, area=area, **details))

    def natural(start, area, length, shape):
        surface, ambient = t[start], t["ambient"]
        tf = (surface + ambient) / 2
        k, nu, pr = air(tf, o, a)
        ra = 9.80665 * abs(surface - ambient) * length**3 * pr / ((tf + KELVIN) * nu**2)
        if shape == "cylinder":
            nusselt = (0.60 + 0.387 * ra**(1/6) / (1 + (0.559/pr)**(9/16))**(8/27))**2
        else:
            nusselt = (0.825 + 0.387 * ra**(1/6) / (1 + (0.492/pr)**(9/16))**(8/27))**2
        film(start, "ambient", "natural convection " + shape, nusselt*k/length, area,
             length=length, rayleigh=ra, nusselt=nusselt, air_k=k, pr=pr, film_c=tf)

    def radiation(start, area):
        ts, tr = t[start] + KELVIN, t["radiant_ambient"] + KELVIN
        emissivity = o["emissivity"] * o["radiation_efficiency"]
        h = emissivity * SIGMA * (ts + tr) * (ts**2 + tr**2)
        film(start, "radiant_ambient", "radiation", h, area, emissivity=emissivity,
             surface_k=ts, surroundings_k=tr, sigma=SIGMA)

    ns = g["slots"]
    ls, lr = g["stator_length"], g["rotor_length"]
    ri, ro, rh = [g[key] / 2 for key in ("stator_id", "stator_od", "housing_od")]
    rmag, rshaft = [g[key] / 2 for key in ("rotor_od", "shaft_od")]
    rsteel = rmag - g["magnet_thickness"]
    root = ri + g["slot_depth"]
    ry, rr = math.sqrt(root*ro), math.sqrt(rshaft*rsteel)
    rt = (ri + root) / 2
    mag_coverage = g["magnet_electrical_arc"] / 180
    ks, _ = laminate(m["stator_steel"], m["interlamination_stator"], m["stator_stacking"])
    kr, krz = laminate(m["rotor_steel"], m["interlamination_rotor"], m["rotor_stacking"])
    k_ref, _, _ = air(o["ambient"], o, a)
    air_gap = lambda t1, t2: air((t[t1] + t[t2]) / 2, o, a)[0]

    area_sy = 2 * math.pi * ro * ls
    r_yoke = radial(ry, ro, ls, ks)
    k_gap = air_gap("stator_yoke", "housing")
    r_interface = axial(gaps["stator_housing"], area_sy, k_gap)
    add("stator_yoke", "housing", "radial yoke and fit", "R_annulus + gap/(k*A)",
        r_yoke+r_interface, dict(r_inner=ry, r_outer=ro, length=ls, k=ks,
        area=area_sy, gap=gaps["stator_housing"], gap_air_k=k_gap))
    area_tooth = ns * g["tooth_width"] * ls
    add("stator_tooth", "stator_yoke", "tooth root and inner yoke", "L/(k*A) + R_annulus",
        axial(root-rt, area_tooth, ks) + radial(root, ry, ls, ks),
        dict(distance=root-rt, area=area_tooth, k=ks, r_inner=root, r_outer=ry, length=ls))

    slot_depth = g["slot_depth"] - g["tip_depth"]
    width = g["slot_gross_area"] / slot_depth
    pack_width = width - 2*w["liner_thickness"]
    pack_depth = slot_depth - w["liner_thickness"]
    pack_area = pack_width * pack_depth
    shell_ratio = (w["bare_wire_diameter"] / w["coated_wire_diameter"])**2
    resin = w["slot_impregnation_fraction"] * m["resin"] + (1-w["slot_impregnation_fraction"]) * k_ref
    coated = composite_2d(m["enamel"], m["copper"], shell_ratio)
    k_slot = composite_2d(resin, coated, w["slot_copper_fill"] / shell_ratio)
    for end, area, distance in (
        ("stator_tooth", 2*ns*pack_depth*ls, pack_width/6),
        ("stator_yoke", ns*pack_width*ls, pack_depth/3),
    ):
        k_gap = air_gap("active_winding", end)
        r_total = (distance/k_slot + w["liner_thickness"]/m["liner"]
                   + w["liner_to_steel_gap"]/k_gap) / area
        add("active_winding", end, "winding transverse and liner", "sum(L/k)/A", r_total,
            dict(area=area, effective_pack_distance=distance, pack_k=k_slot,
                 liner_thickness=w["liner_thickness"], liner_k=m["liner"],
                 liner_gap=w["liner_to_steel_gap"], gap_air_k=k_gap,
                 resin_air_k=resin, coated_wire_k=coated,
                 wire_fraction=w["slot_copper_fill"]/shell_ratio))

    k_airgap, nu, pr = air((t["magnet"] + t["stator_tooth"]) / 2, o, a)
    overlap = min(lr, ls, g["magnet_length"])
    gap = g["air_gap"]
    velocity = o["speed"] * 2 * math.pi / 60 * rmag
    re_gap = velocity * gap / nu
    ta = re_gap * math.sqrt(gap / rmag)
    if ta <= 41:
        nu_gap = 2.0
    elif ta <= 100:
        nu_gap = max(2.0, 0.202 * ta**0.63 * pr**0.27)
    else:
        nu_gap = max(2.0, 0.386 * ta**0.5 * pr**0.27)
    rmid_mag = math.sqrt(rmag*rsteel)
    area_gap = 2 * math.pi * rmag * overlap * mag_coverage
    r_mag_out = radial(rmid_mag, rmag, overlap, m["magnet"], mag_coverage)
    r_tooth_out = axial(rt-ri, area_tooth*mag_coverage, ks)
    h_gap = nu_gap*k_airgap/(2*gap)
    add("magnet", "stator_tooth", "magnet half, rotating air gap and tooth half",
        "R_annulus + 1/(h*A) + L/(k*A)", r_mag_out+1/(h_gap*area_gap)+r_tooth_out,
        dict(area=area_gap, gap=gap, pr=pr, re=re_gap, taylor=ta, nusselt=nu_gap,
             h=h_gap, air_k=k_airgap, r_magnet_half=r_mag_out, r_tooth_half=r_tooth_out))
    recess_fraction = 1 - mag_coverage
    air_recess = air_gap("rotor_yoke", "stator_tooth")
    steel_half = radial(rr, rsteel, lr, kr, recess_fraction)
    tooth_half = axial(rt-ri, area_tooth*recess_fraction, ks)
    recess = radial(rsteel, ri, overlap, air_recess, recess_fraction)
    add("rotor_yoke", "stator_tooth", "inter-pole recess upper-bound resistance",
        "R_steel + R_stagnant_air + R_tooth", steel_half+recess+tooth_half,
        dict(coverage=recess_fraction, air_k=air_recess, r_steel=steel_half,
             r_air=recess, r_tooth=tooth_half, air_r_inner=rsteel, air_r_outer=ri, length=overlap))
    area_mag_contact = 2 * math.pi * rsteel * overlap * mag_coverage
    k_gap = air_gap("magnet", "rotor_yoke")
    r_magnet = radial(rsteel, rmid_mag, overlap, m["magnet"], mag_coverage)
    r_rotor = radial(rr, rsteel, lr, kr, mag_coverage)
    add("magnet", "rotor_yoke", "magnet, bond equivalent gap and rotor steel",
        "R_magnet + gap/(k*A) + R_rotor",
        r_magnet + axial(gaps["magnet_rotor"], area_mag_contact, k_gap) + r_rotor,
        dict(r_magnet=r_magnet, r_rotor=r_rotor, area=area_mag_contact,
             gap=gaps["magnet_rotor"], gap_air_k=k_gap))
    k_gap = air_gap("rotor_yoke", "shaft")
    add("rotor_yoke", "shaft", "rotor radial steel and shaft fit",
        "R_annulus + gap/(k*A)",
        radial(rshaft, rr, lr, kr) + axial(gaps["rotor_shaft"], 2*math.pi*rshaft*lr, k_gap),
        dict(r_inner=rshaft, r_outer=rr, length=lr, k=kr, gap=gaps["rotor_shaft"], gap_air_k=k_gap))

    height = rh-ro-j["base_thickness"]-j["cover_thickness"]
    pass_count = j["straight_length_total"] / ls
    duct_width = j["section_area"] / height
    perimeter = 2*(height+duct_width)
    dh = 4*j["section_area"]/perimeter
    wet_area = perimeter*j["straight_length_total"]
    base_area = duct_width*j["straight_length_total"]
    props = water((t["coolant_inlet"]+t["coolant_outlet"])/2, j)
    coolant_speed = j["flow"]/(j["flow_paths"]*j["section_area"])
    re = coolant_speed*dh/props["viscosity"]
    pr = props["density"]*props["viscosity"]*props["heat_capacity"]/props["conductivity"]
    nu_duct = jacket_nusselt(re, pr, dh, ls, min(duct_width, height)/max(duct_width, height))
    h_d = nu_duct*props["conductivity"]/dh
    if j["duct_wall_thickness"] != 0:
        raise ValueError("V1 jacket equations assume bare aluminium channels")
    wall_r = axial(j["base_thickness"], base_area, m["housing"])
    film_r = 1/(h_d*wet_area)
    mcp = props["density"]*j["flow"]*props["heat_capacity"]
    # Uniform wall plug flow expressed against the outlet temperature.
    equivalent_r = 1 / (mcp * math.expm1(1/((wall_r+film_r)*mcp)))
    add("housing", "coolant_outlet", "jacket wall, film and plug-flow correction",
        "R_out=1/(C_flow*expm1(1/((R_wall+R_film)*C_flow)))", equivalent_r,
        dict(wall_r=wall_r, film_r=film_r, base_area=base_area, wetted_area=wet_area,
             flow_area=j["section_area"], channels=pass_count, length_total=j["straight_length_total"],
             development_length=ls, duct_height=height, equivalent_width=duct_width, hydraulic_diameter=dh,
             velocity=coolant_speed, re=re, pr=pr, nusselt=nu_duct, h=h_d, **props))
    add("coolant_outlet", "coolant_inlet", "coolant enthalpy transport",
        "R=1/(rho*Vdot*cp)", 1/mcp,
        dict(density=props["density"], flow=j["flow"], heat_capacity=props["heat_capacity"]), True)

    outside_length = g["motor_length"]-g["endcap_front_thickness"]-g["endcap_rear_thickness"]
    natural("housing", 2*math.pi*rh*outside_length, 2*rh, "cylinder")
    radiation("housing", 2*math.pi*rh*outside_length)
    housing_metal_area = ring(ro, rh) - pass_count*j["section_area"]
    copper_area = ns*pack_area*w["slot_copper_fill"]
    end_h = 15*(1+0.4*(a["end_air_velocity_ratio"]*velocity)**0.9)
    for side, fraction in (("front", a["end_same_copper_length_fraction"]),
                           ("rear", 1-a["end_same_copper_length_fraction"])):
        ew, ea, ec, b = [f"{part}_{side}" for part in ("end_winding", "end_air", "endcap", "bearing")]
        ext = g[f"shaft_{side}_extension"]
        length_cap = g[f"endcap_{side}_thickness"]
        shaft_end = g[f"shaft_{side}_od"]/2
        bearing_out = g[f"bearing_{side}_od"]/2
        bwidth = g[f"bearing_{side}_width"]
        cavity = outside_length/2-ls/2
        length_end_turn = w["end_turn_length_both_ends"]*fraction
        winding_length = g[f"end_{side}_overhang"]
        # Each end turn connects two active legs, so the area for end-turn
        # volume is half the total area of the active legs.
        end_volume = copper_area/2*length_end_turn
        inner = ri + g[f"end_{side}_bore_gap"]
        outer = math.sqrt(inner**2 + end_volume/(math.pi*w["end_copper_fill"]*winding_length))
        if outer >= rh:
            raise ValueError(f"Equivalent {side} end winding exceeds housing")
        ew_area = 2*math.pi*(inner+outer)*winding_length + ring(inner, outer)
        wire_path = (ls+length_end_turn)/2
        add("active_winding", ew, "longitudinal copper conduction", "L/(k*A)",
            axial(wire_path, copper_area, m["copper"]),
            dict(length=wire_path, area=copper_area, k=m["copper"], end_copper_volume=end_volume,
                 end_copper_mass=end_volume*m["copper_density"]))
        # Composite half-thickness to the surface in series with the air film.
        er = w["end_impregnation_fraction"]*m["end_resin"]+(1-w["end_impregnation_fraction"])*k_ref
        ke = composite_2d(er, coated, w["end_copper_fill"]/shell_ratio)
        effective_depth = (outer-inner)/6
        add(ew, ea, "end winding composite and convection", "L/(k*A) + 1/(h*A)",
            (effective_depth/ke+1/end_h)/ew_area, dict(area=ew_area, k=ke,
            distance=effective_depth, h=end_h, radius_inner=inner, radius_outer=outer,
            overhang=winding_length, mean_air_speed=a["end_air_velocity_ratio"]*velocity))
        film(ea, "housing", "end-space convection", end_h, 2*math.pi*ro*cavity,
             radius=ro, cavity_length=cavity, mean_air_speed=a["end_air_velocity_ratio"]*velocity)
        cap_area = ring(bearing_out, rh)
        film(ea, ec, "end-space convection", end_h, cap_area,
             radius_inner=bearing_out, radius_outer=rh, mean_air_speed=a["end_air_velocity_ratio"]*velocity)
        rotor_face = ring(rshaft, rsteel)
        add("rotor_yoke", ea, "rotor axial stack and face convection", "L/(k*A) + 1/(h*A)",
            (lr/(2*krz)+1/end_h)/rotor_face,
            dict(area=rotor_face, length=lr/2, k_axial=krz, h=end_h))
        add("magnet", ea, "magnet axial path and face convection", "L/(k*A) + 1/(h*A)",
            (g["magnet_length"]/(2*m["magnet"])+1/end_h)/ring(rsteel, rmag)/mag_coverage,
            dict(area=ring(rsteel,rmag)*mag_coverage, length=g["magnet_length"]/2, k=m["magnet"], h=end_h))
        k_gap = air_gap("housing", ec)
        rim_area = ring(ro,rh)
        spread_r = radial(math.sqrt(bearing_out*rh),ro,length_cap,m["endcap"])
        housing_r = axial(cavity,housing_metal_area,m["housing"])
        add("housing", ec, "axial housing to flange and radial endcap spreading",
            "L/(k*A_metal) + gap/(k_air*A_rim) + R_spreading",
            housing_r + axial(gaps[f"housing_endcap_{side}"],rim_area,k_gap) + spread_r,
            dict(r_axial=housing_r, r_spreading=spread_r, area_metal=housing_metal_area,
                 area_rim=rim_area, length=cavity, gap=gaps[f"housing_endcap_{side}"], gap_air_k=k_gap))
        k_b_air, _, _ = air((t["shaft"]+t[ec])/2,o,a)
        bearing_mean = math.sqrt(shaft_end*bearing_out)
        mean_area = 2*math.pi*bearing_mean*bwidth
        rb_half = axial(gaps[f"bearing_effective_{side}"]/2,mean_area,k_b_air)
        r_shaft = axial(lr/2,math.pi*rshaft**2,m["shaft"]) + axial(
            cavity-bwidth/2, math.pi*shaft_end**2,m["shaft"]
        )
        inner_area, outer_area = 2*math.pi*shaft_end*bwidth, 2*math.pi*bearing_out*bwidth
        r_inner_air = axial(gaps[f"bearing_shaft_{side}"], inner_area, k_b_air)
        r_outer_air = axial(gaps[f"bearing_endcap_{side}"], outer_area, k_b_air)
        running_gap = gaps[f"bearing_effective_{side}"]/2
        r_inner_steel = radial(shaft_end, bearing_mean-running_gap, bwidth, m["bearing_steel"])
        r_outer_steel = radial(bearing_mean+running_gap, bearing_out, bwidth, m["bearing_steel"])
        add("shaft", b, "shaft conduction, bearing seat, ring and half effective gap",
            "R_shaft + R_seat + R_ring + R_gap/2", r_shaft+r_inner_air+r_inner_steel+rb_half,
            dict(r_shaft=r_shaft, r_seat=r_inner_air, r_ring=r_inner_steel,
                 r_gap_half=rb_half, seat_area=inner_area, running_gap_half=running_gap,
                 running_area=mean_area, air_k=k_b_air))
        r_ec = radial(bearing_out, math.sqrt(bearing_out*rh), length_cap, m["endcap"])
        add(b, ec, "bearing gap, ring, seat and endcap spreading",
            "R_gap/2 + R_ring + R_seat + R_endcap", rb_half+r_outer_steel+r_outer_air+r_ec,
            dict(r_endcap=r_ec, r_seat=r_outer_air, r_ring=r_outer_steel,
                 r_gap_half=rb_half, seat_area=outer_area, running_gap_half=running_gap,
                 running_area=mean_area, air_k=k_b_air))
        natural(ec, cap_area, 2*rh, "vertical plate")
        radiation(ec, cap_area)
        if ext > 0:
            natural("shaft", 2*math.pi*shaft_end*ext, 2*shaft_end, "cylinder")

    metrics = dict(
        stator_k_radial=ks, stator_k_axial=laminate(
            m["stator_steel"],m["interlamination_stator"],m["stator_stacking"])[1],
        rotor_k_radial=kr, rotor_k_axial=krz, slot_pack_k=k_slot,
        winding_copper_cross_section_m2=copper_area, equivalent_slot_pack_area_m2=pack_area,
        active_copper_mass_kg=copper_area*ls*m["copper_density"],
        jacket_re=re, jacket_pr=pr, jacket_nu=nu_duct, jacket_h=h_d, airgap_taylor=ta,
        airgap_nu=nu_gap, endspace_h=end_h, coolant_capacity_rate_w_k=mcp,
    )
    return branches, metrics


def solve(data):
    o = data["operating"]
    boundary = {"ambient": o["ambient"], "radiant_ambient": o["radiant_ambient"],
                "coolant_inlet": o["coolant_inlet"]}
    p = powers(data)
    t = {name: o["coolant_inlet"] for name in p}
    t.update(boundary)
    # The first network establishes the complete node order before iteration.
    for name in ("housing", "shaft", "endcap_front", "endcap_rear", "coolant_outlet"):
        t[name] = o["coolant_inlet"]
    names = list(t)
    indices = {name: i for i, name in enumerate(names)}
    fixed = np.array([name in boundary for name in names])
    free = ~fixed
    x = np.array(list(t.values()), dtype=float)
    source = np.array([p.get(name, 0.) for name in names])
    for step in range(1, 401):
        branches, details = build_network(data, dict(zip(names, x)))
        matrix = np.zeros((len(x), len(x)))
        for branch in branches:
            i, j = indices[branch.start], indices[branch.end]
            conductance = 1/branch.resistance_k_w
            matrix[i, i] += conductance
            matrix[i, j] -= conductance
            if not branch.directed:
                matrix[j, j] += conductance
                matrix[j, i] -= conductance
        next_free = np.linalg.solve(matrix[np.ix_(free, free)],
                                    source[free] - matrix[np.ix_(free, fixed)] @ x[fixed])
        change = np.max(np.abs(next_free-x[free]))
        x[free] += 0.65*(next_free-x[free])
        if change < 1e-10:
            break
    else:
        raise RuntimeError("Steady-state iteration did not converge")

    temperatures = dict(zip(names,x))
    branches, details = build_network(data, temperatures)
    net = dict.fromkeys(names,0.)
    flows = []
    for branch in branches:
        q = (temperatures[branch.start]-temperatures[branch.end])/branch.resistance_k_w
        net[branch.start] += q
        if not branch.directed:
            net[branch.end] -= q
        flows.append(float(q))
    residual = {name:float(net[name]-p.get(name,0.)) for name in names if name not in boundary}
    heat = {name:float(-net[name]) for name in boundary}
    heat["coolant_transport"] = sum(q for branch,q in zip(branches,flows) if branch.directed)
    generated = sum(p.values())
    details.update(iterations=step, last_update_c=float(change), generated_w=generated,
                   sinks_w=heat, closure_w=generated-sum(heat.values()),
                   max_node_residual_w=max(map(abs,residual.values())))
    return temperatures, p, residual, branches, flows, details


def write_results(directory, result):
    temperatures, power, residual, branches, flows, details = result
    directory.mkdir(parents=True, exist_ok=True)
    with (directory/"temperatures.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["node","temperature_c","source_w","residual_w","fixed"])
        for name,value in temperatures.items():
            writer.writerow([name,value,power.get(name,0.),residual.get(name,""),name not in residual])
    with (directory/"branches.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow([*Branch.__annotations__, "heat_start_to_end_w"])
        for branch,q in zip(branches,flows):
            row = asdict(branch)
            row["inputs_si"] = json.dumps(row["inputs_si"],ensure_ascii=False)
            writer.writerow([*row.values(),q])
    with (directory/"balance.json").open("w", encoding="utf-8") as stream:
        json.dump(details,stream,indent=2)
        stream.write("\n")


def winding_average(data, result):
    temperatures = result[0]
    active_length = 2*data["geometry"]["stator_length"]
    end_length = data["winding"]["end_turn_length_both_ends"]
    front_fraction = data["assumptions"]["end_same_copper_length_fraction"]
    end_average = (front_fraction*temperatures["end_winding_front"]
                   + (1-front_fraction)*temperatures["end_winding_rear"])
    return (active_length*temperatures["active_winding"]+end_length*end_average)/(
        active_length+end_length
    )


def compare_reference(directory, reference_file, data, result):
    with reference_file.open(newline="", encoding="utf-8-sig") as stream:
        reference = {int(row["node_id"]): float(row["temperature_c"])
                     for row in csv.DictReader(stream)}
    temperatures = result[0]
    pairs = [
        (name, temperatures[name], reference[node_id], "component proxy")
        for name, node_id in (("housing",1), ("stator_yoke",9), ("magnet",13),
                              ("rotor_yoke",15), ("shaft",16))
    ]
    pairs.extend([
        ("whole winding copper average", winding_average(data,result),
         97.2906849062518, "Motor-CAD aggregate API output for Basic_Model"),
        ("homogenized tooth", temperatures["stator_tooth"], (reference[351]+reference[374])/2,
         "diagnostic mean of Tooth(C1) and Tooth(C2) centre-slice nodes"),
        ("coolant outlet", temperatures["coolant_outlet"], reference[29],
         "diagnostic versus Motor-CAD active water-jacket fluid node"),
        ("highest winding lump", max(temperatures[name] for name in
         ("active_winding","end_winding_front","end_winding_rear")), reference[361],
         "diagnostic versus Motor-CAD local hotspot; excluded from error metrics"),
    ])
    with (directory/"comparison.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["quantity","analytical_c","motorcad_c","error_c","absolute_error_c","basis"])
        for name, prediction, measured, basis in pairs:
            writer.writerow([name,prediction,measured,prediction-measured,abs(prediction-measured),basis])
    for title, selected in (("Six component/aggregate comparisons", pairs[:6]),
                            ("With tooth mean proxy", pairs[:7])):
        errors = np.array([prediction-measured for _,prediction,measured,_ in selected])
        print(f"{title}: MAE {np.mean(np.abs(errors)):.4f} C, "
              f"RMSE {np.sqrt(np.mean(errors**2)):.4f} C, max {np.max(np.abs(errors)):.4f} C")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT/"motor_input.json")
    parser.add_argument("--output", type=Path, default=ROOT/"analytical_v1")
    parser.add_argument("--reference", type=Path, help="optional Basic_Model reference comparison")
    args = parser.parse_args()
    data = read_motor(args.input)
    result = solve(data)
    if result[-1]["max_node_residual_w"] > 1e-6 or abs(result[-1]["closure_w"]) > 1e-6:
        parser.exit(1, "The converged solution failed the energy-balance check\n")
    write_results(args.output, result)
    print(f"Solved {len(result[0])} nodes and {len(result[3])} branches in "
          f"{result[-1]['iterations']} iterations")
    print(f"Energy closure {result[-1]['closure_w']:.3e} W")
    print(f"Results: {args.output.resolve()}")
    if args.reference:
        compare_reference(args.output, args.reference, data, result)


if __name__ == "__main__":
    main()
