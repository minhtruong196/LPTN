# Kiểm chứng bộ giải LPTN ở trạng thái xác lập

Mô hình `Basic_Model` là SPMSM 18 rãnh, 4 cực, chạy ở 1500 rpm với áo nước trong vỏ và đối lưu tự nhiên ra môi trường. Nghiệm Python từ các ma trận gốc khớp với nhiệt độ tham chiếu Motor-CAD 2025.2.2.1 tại cả 185 nút. Sai lệch lớn nhất là **$2.30\times10^{-12}$ °C**, dưới ngưỡng 0.01 °C.

## Chạy lại

```powershell
python lptn_steady_state.py --reference motorcad_reference.csv
```

Script cần Python 3.9 trở lên và NumPy. Đường dẫn mặc định đến `.rmf` là `Basic_Model/MatrixExportData/Basic_Model.rmf`, tính từ vị trí script. Có thể truyền đường dẫn `.rmf` khác làm đối số vị trí và dùng `--output` để đổi tên CSV. Nếu bỏ `--reference`, kết quả nhiệt độ và cân bằng năng lượng vẫn được xuất. Các cột tham chiếu và sai số được để trống.

[lptn_temperatures.csv](lptn_temperatures.csv) chứa ID, tên, nhóm, nhiệt độ, trạng thái, công suất nguồn, nhiệt dung và số dư cân bằng cho các nút tương ứng. Quy ước `error_c` là Python trừ Motor-CAD. [motorcad_reference.csv](motorcad_reference.csv) lưu các giá trị do `get_node_temperature(node_id)` trả về, giữ nguyên độ chính xác API. Tôi chạy lại phân tích xác lập trong Motor-CAD trên bản sao tạm của `.mot` và thư mục kết quả kèm theo để thu dữ liệu tham chiếu. Script Python đọc các ma trận đã xuất ban đầu. Kiểm tra SHA-256 cho thấy bộ ma trận, `.mot` và `.bak` gốc giữ nguyên trong quá trình kiểm chứng. [Ansys Automation FAQ](https://ansyshelp.ansys.com/public/Views/Secured/MotorCAD/v252/en/Motor-CAD_UG/MotorCAD/topics/activex_faq.html)

## Định dạng tệp và quy ước

| Tệp | Nội dung quan sát được | Đơn vị |
| --- | --- | --- |
| `.rmf` | Ma trận 185 × 185, có nhãn nút ở đầu mỗi hàng và cột | °C/W |
| `.cmf` | 184 giá trị nhiệt dung, bỏ qua Ambient | J/K |
| `.pmf` | 184 giá trị công suất nguồn, bỏ qua Ambient | W |
| `.tmf` | 185 nhiệt độ biên hoặc mã `-10000000` cho nút tự do | °C |
| `.nmf` | 185 nhãn nút chia thành các nhóm có tiêu đề trong ngoặc vuông | — |

Tất cả các tệp đều ghi `Number of nodes = 184`. Trong bộ xuất này, con số đó đếm số nút ngoài Ambient. Các tệp số dùng dấu `;` giữa các trường. ID nút không liên tục, từ 0 đến 2624, nên script ghép các hàng, cột, vector và nhóm theo ID trong nhãn `ID (Tên)`. Công suất và nhiệt dung của Ambient được điền 0 vì `.pmf` và `.cmf` bỏ qua nút này. Nhiệt dung được đọc và lưu trong CSV. Phương trình xác lập độc lập với nhiệt dung vì $dT/dt=0$. [Ansys Export Thermal Matrices](https://ansyshelp.ansys.com/public/Views/Secured/MotorCAD/v252/en/Motor-CAD_UG/MotorCAD/topics/matrix_export.html)

- Đường chéo `.rmf` có 185 giá trị 0, tương ứng với phần tử tự nối. Tệp gốc có 0 phần tử ngoài đường chéo bằng 0. Script báo lỗi nếu gặp trường hợp ngoài đường chéo này vì cách mã hóa chưa được xác định cho nó.
- Các giá trị $10^9$, $2\times10^9$ và $3\times10^9$ °C/W lần lượt xuất hiện ở 33 297, 16 và 4 vị trí ngoài đường chéo. Chúng biểu thị mạch hở trong bộ xuất này. Có 723 phần tử dẫn nhiệt khác 0 sau khi đọc các mã mạch hở, trong đó 108 phần tử có dấu âm. Giá trị và dấu của mọi điện trở hữu hiệu được giữ nguyên.
- Ma trận có một cặp bất đối xứng. $R_{29,132}=0.004072125486619$ °C/W, và $R_{132,29}$ mang mã mạch hở $10^9$. Vì vậy phương trình của `HousingWJ_A` (29) phụ thuộc vào nhiệt độ đầu vào `HousingWJ_Inlet_F` (132). Chiều ghép này cho phép nước mang nhiệt xuôi dòng. [Ansys Fluid Temperature Calculation Method](https://ansyshelp.ansys.com/public/Views/Secured/MotorCAD/v252/en/Motor-CAD_UG/MotorCAD/topics/fluidtemperaturecalculationmethod.html)
- Tệp `.tmf` ấn định nút 0 `Ambient` ở 40 °C và nút 132 `HousingWJ_Inlet_F` ở 65 °C. Cả 183 nút tự do đều có đường phụ thuộc tới biên. Với một nút tự do hoàn toàn cô lập có công suất bằng 0, script giữ dòng CSV và để trống nhiệt độ. Nút cô lập có nguồn nhiệt, hoặc một cụm tự do thiếu điều kiện biên, sẽ sinh thông báo lỗi theo ID.

## Phương trình

Với mỗi cặp $i\ne j$, lấy $g_{ij}=1/R_{ij}$ cho nhánh hữu hiệu và $g_{ij}=0$ cho ô mạch hở. Đặt $g_{ii}=0$. Hàng $i$ xác định các hệ số trong cân bằng năng lượng của nút $i$.

$$
\sum_j g_{ij}(T_i-T_j)=P_i, \qquad
K_{ij}=-g_{ij}\ (i\ne j), \qquad K_{ii}=\sum_j g_{ij}.
$$

Với tập nút tự do $F$ và tập nút cố định $B$, NumPy giải hệ

$$
K_{FF}T_F=P_F-K_{FB}T_B.
$$

Cách lập hệ giữ nguyên các nhánh qua biên và tất cả các nút trong kết quả. Để kiểm tra độc lập với phép nhân ma trận, script tính lại công suất từng nhánh bằng $g_{ij}(T_i-T_j)$. Số dư ở nút tự do là tổng công suất nhánh trừ $P_i$. Tại biên, `boundary_removal_w` là công suất nguồn tại nút trừ tổng công suất theo các nhánh của hàng đó, với giá trị dương biểu thị nhiệt thoát. Do ma trận bất đối xứng, cặp coolant đóng góp thêm một hạng $g_{29,132}(T_{29}-T_{132})$ vào cân bằng toàn mạng.

## Thuật toán và cách lần theo liên kết nút

1. Lấy thứ tự ID từ hàng tiêu đề `.rmf` và tạo ánh xạ từ ID Motor-CAD sang chỉ số ma trận. Dùng ánh xạ đó để ghép từng hàng điện trở với công suất trong `.pmf`, điều kiện biên trong `.tmf` và nhóm trong `.nmf`. Nhãn như `Housing (1F)` và `Housing (1R)` chỉ các nút riêng biệt.
2. Để tìm các nút đi vào phương trình của nút $i$, đọc **hàng $i$** và lấy ID $j$ của từng cột có điện trở hữu hiệu. Đổi từng $R_{ij}$ thành $g_{ij}=1/R_{ij}$. Có thể đọc thêm **cột $i$** để biết những phương trình nào phụ thuộc vào $T_i$. So sánh hai ô $R_{ij}$ và $R_{ji}$ để nhận diện ghép hai chiều hoặc một chiều.
3. Với mỗi nhánh hữu hiệu ở hàng $i$, cộng $g_{ij}$ vào phần tử đường chéo $K_{ii}$ và ghi $-g_{ij}$ vào cột $j$ của cùng hàng. Ví dụ từ `.rmf`, cặp nút 343 `SlotCentre(C1)` và 344 `Liner(C1)` có $R_{343,344}=R_{344,343}=-0.595347778770612$ °C/W. Nhánh này đóng góp độ dẫn âm vào hai phần tử đường chéo và hệ số dương vào hai phần tử ngoài đường chéo của $K$.
4. Với mỗi phương trình nút tự do, chuyển các hạng chứa nhiệt độ biên đã biết sang vế phải. Giải đồng thời các phương trình bằng `numpy.linalg.solve`. Cuối cùng, gộp nhiệt độ đã giải và nhiệt độ biên theo ID gốc, rồi tính lại cân bằng từng hàng từ các nhánh.

### Ví dụ thực tế tại nút 29 `HousingWJ_A`

Hàng 29 của `.rmf` có đúng 10 liên kết hữu hiệu. Sơ đồ gộp sáu nút vỏ theo lát cắt cho dễ đọc. Mũi tên một chiều biểu thị $T_{132}$ xuất hiện trong phương trình của nút 29. Mũi tên hai chiều biểu thị mỗi nhiệt độ xuất hiện trong phương trình của nút còn lại.

```mermaid
flowchart LR
    I["132 · Coolant inlet · 65 °C"] --> W["29 · HousingWJ_A"]
    H["1 · Housing"] <--> W
    F["2 · Housing_OH_F"] <--> W
    R["6 · Housing_OH_R"] <--> W
    S["376, 751, 1126, 1501, 1876, 2251 · Housing theo lát cắt"] <--> W
```

| ID cột $j$ | Nhánh đi vào phương trình nút 29 | $R_{29,j}$ (°C/W) | Số hạng $g_{29,j}(T_{29}-T_j)$ (W) |
| --- | --- | ---: | ---: |
| 1 | `Housing` | 0.016225544513684 | −38.586707 |
| 2 | `Housing_OH_F` | 0.00379298443177029 | −2.996464 |
| 6 | `Housing_OH_R` | 0.00379298443177029 | −3.387688 |
| 376, 751, 1126, 1501, 1876, 2251 | Sáu nút `Housing` theo lát cắt | 0.016225544513684 mỗi nhánh | −228.346368 cộng sáu nhánh |
| 132 | `HousingWJ_Inlet_F` | 0.004072125486619 | +273.317226 |

`.pmf` ghi $P_{29}=0$ W. Tại nghiệm $T_{29}=66.112982043448$ °C, tổng các số hạng từ chín nút vỏ là −273.317226 W. Hạng dòng nước bằng +273.317226 W, nên hai phần cân bằng. Hàng 132 dùng mã mạch hở ở cột 29 và `.tmf` giữ đầu vào ở 65 °C.

## Kết quả

| Tập nút | MAE (°C) | RMSE (°C) | Sai lệch tuyệt đối lớn nhất (°C) |
| --- | ---: | ---: | ---: |
| 185 nút có tham chiếu | 4.93e−13 | 6.63e−13 | 2.30e−12 |
| 183 nút tự do | 4.99e−13 | 6.66e−13 | 2.30e−12 |

Số dư tuyệt đối lớn nhất tại nút tự do là **2.52e−11 W**, với RMS **2.57e−12 W**. Tổng nguồn là **322.932500000 W**. Ambient nhận **49.615273626 W**, và nước làm mát mang đi **273.317226374 W**. Chênh lệch giữa nguồn và hai đường thoát nhiệt là **2.55e−11 W**.

| ID | Nút | Sai lệch Python − Motor-CAD (°C) |
| ---: | --- | ---: |
| 1116 | `SlotCentre(C2) (1R)` | −2.302e−12 |
| 1093 | `SlotCentre(C1) (1R)` | −2.146e−12 |
| 342 | `Wedge` | +2.032e−12 |
| 1842 | `Wedge (2R)` | +1.791e−12 |
| 717 | `Wedge (1F)` | −1.648e−12 |

Tất cả chín giá trị đối chiếu sơ bộ có ID nút trực tiếp đều khớp tới một chữ số thập phân. Trong nhóm cuộn dây, nút 361 `EWdg_End_R(C2)` đạt **101.662717968 °C** và nút 345 `Liner_yoke` đạt **82.489158615 °C**. Cả hai khớp với giá trị cực đại và cực tiểu do API Motor-CAD trả về. `T_[Winding_Average]` là đại lượng tổng hợp theo thể tích do Motor-CAD báo cáo, **97.290684906 °C**, làm tròn thành 97.3 °C. Thống kê sai lệch trong bảng dùng các cặp nhiệt độ có cùng ID nút. [Ansys Temperature Output Data](https://ansyshelp.ansys.com/public/Views/Secured/MotorCAD/v252/en/Motor-CAD_UG/MotorCAD/topics/temperatureoutputdata.html)

### Truy nguyên sai lệch

Khi thử chỉ coi $10^9$ °C/W là mạch hở, sai lệch lớn nhất là $2.01\times10^{-8}$ °C. Thay vector nhiệt độ Motor-CAD vào cân bằng nhánh cho thấy số dư tập trung ở tám cặp vỏ hoặc nắp với đầu cuộn dây, đúng các vị trí có $R=2\times10^9$ °C/W. Sau khi nhận diện các ô này là mạch hở, phần sai lệch còn lại tập trung ở hai cặp rotor–nam châm `124–126` và `125–127`, có $R=3\times10^9$ °C/W. Khi đọc cả ba mã mạch hở, số dư lớn nhất của vector Motor-CAD trên ma trận gốc giảm còn $1.28\times10^{-11}$ W. Giữ tất cả mã $10^9$ như nhánh dẫn nhiệt yếu làm thay đổi nghiệm tới khoảng $3.23\times10^{-5}$ °C.

Bộ ma trận xuất lại từ lần chạy tham chiếu có cùng nguồn, nhiệt dung và nhiệt độ biên. Trong `.rmf`, 15 phần tử thay đổi ở chữ số cuối với chênh lệch tối đa $1.01\times10^{-16}$ °C/W. Hai bộ ma trận khi giải bằng Python cho nhiệt độ chênh nhau tối đa $3.58\times10^{-12}$ °C. Sai lệch cuối ở mức số học dấu phẩy động và độ chính xác của dữ liệu xuất.
