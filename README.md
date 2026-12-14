# Nghiên cứu LPTN cho SPMSM Basic_Model

Nghiên cứu mô hình nhiệt xác lập cho SPMSM 18 rãnh, 4 cực ở 1500 rpm. V1 giải tích gồm **19 nút và 35 nhánh**, được lưu làm baseline chưa hiệu chỉnh. Ưu tiên hiện tại là học và kiểm tra các giả thiết của V1 trước khi đối chiếu với FEA nhiệt.

## Chạy V1

Cần Python và NumPy. Kết quả hiện tại được kiểm tra với Python 3.9 và NumPy 2.0.2.

```powershell
python -m pip install numpy
python lptn_analytical_v1.py --reference motorcad_reference.csv --output runs/analytical_v1
```

V1 đọc [đầu vào vật lý](motor_input.json) và chạy độc lập với Motor-CAD. Tham số `--reference` bổ sung bảng đối chiếu sau khi giải. Thư mục `runs/` là nơi lưu lần chạy mới. Các kết quả baseline nằm trong [analytical_v1](analytical_v1).

## Hai giai đoạn đã hoàn thành

- [Kiểm chứng bộ giải xác lập](LPTN_report.md) tái lập nghiệm của mạng Motor-CAD 185 nút từ năm tệp ma trận trong [Basic_Model/MatrixExportData](Basic_Model/MatrixExportData). Chạy `python lptn_steady_state.py --reference motorcad_reference.csv --output runs/motorcad_verification.csv` sau khi tạo thư mục `runs/`.
- [Báo cáo V1 giải tích](LPTN_analytical_v1_report.md) ghi lại sơ đồ mạng, công thức, kết quả đối chiếu và lộ trình nghiên cứu. Các giả thiết của V1 và kết quả baseline được giữ làm mốc cho các lần nghiên cứu sau.

Hồ sơ đối chiếu gồm mô hình [Basic_Model.mot](Basic_Model.mot), bản sao lưu `.bak`, ma trận, kết quả FEA và log trong [Basic_Model](Basic_Model), cùng [slide thiết lập nhiệt](data/Thermal_setup.pptx). Các tệp Motor-CAD gốc có thể chứa tên người dùng, địa chỉ máy chủ license và đường dẫn nội bộ. Repo này dành cho trao đổi riêng trong nhóm nghiên cứu.

## Tài liệu tham khảo

Bốn bài báo dùng trong báo cáo nằm trong thư mục `data/`. Các liên kết DOI dưới đây nhận diện đúng phiên bản bài báo.

- **#6** — Liang và cộng sự, *Tracking of Winding and Magnet Hotspots in SPMSMs Based on Synergized Lumped-Parameter and Sub-Domain Thermal Models*. [DOI](https://doi.org/10.1109/TEC.2022.3158017)
- **#7** — Tran và cộng sự, *Feasibility Study of Carbon Nanotube Winding for Permanent Magnet Synchronous Generator Considering Coupled Electromagnetic–Thermal Aspects*. [DOI](https://doi.org/10.1109/ACCESS.2025.3557500)
- **#11** — Staton và Cavagnino, *Convection Heat Transfer and Flow Calculations Suitable for Electric Machines Thermal Models*. [DOI](https://doi.org/10.1109/TIE.2008.922604)
- **#13** — Boglietti, Cavagnino và Staton, *Determination of Critical Parameters in Electrical Machine Thermal Models*. [DOI](https://doi.org/10.1109/TIA.2008.926233)
