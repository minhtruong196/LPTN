# LPTN giải tích V1 cho SPMSM Basic_Model

Mô hình xác lập độc lập gồm **19 nút và 35 nhánh**, xây dựng từ hình học, vật liệu, tổn hao và điều kiện làm mát. V1 dự báo nhiệt độ vỏ **66.419 °C**, gông stator **75.356 °C** và nhiệt độ đồng trung bình **108.003 °C**. So với Motor-CAD, sai lệch tương ứng là **−0.320 °C**, **+0.027 °C** và **+10.712 °C**. Sai số cuộn dây là giới hạn chính của V1. Kết quả được lưu trước khi đối chiếu nhiệt độ Motor-CAD và được giữ nguyên khi chạy các khảo sát độ nhạy.

## Tệp và cách chạy

~~~powershell
python lptn_analytical_v1.py
python lptn_analytical_v1.py --reference motorcad_reference.csv
~~~

- [motor_input.json](motor_input.json) lưu giá trị, đơn vị và nguồn cho từng đầu vào vật lý. [lptn_analytical_v1.py](lptn_analytical_v1.py) đọc JSON và giải bằng NumPy.
- [temperatures.csv](analytical_v1/temperatures.csv) chứa nhiệt độ, nguồn nhiệt, trạng thái biên và số dư theo nút. [branches.csv](analytical_v1/branches.csv) chứa đủ 35 nhánh, cơ chế, phương trình, thông số SI tại nghiệm, điện trở và công suất. [balance.json](analytical_v1/balance.json) chứa thông số truyền nhiệt và kiểm tra cân bằng toàn mạng.
- [comparison.csv](analytical_v1/comparison.csv) và [sensitivity.csv](analytical_v1/sensitivity.csv) là kết quả đánh giá sau khi lưu V1. Mô hình chạy bằng JSON và NumPy. Tệp tham chiếu chỉ được mở nếu yêu cầu đối chiếu. Kết quả và bộ giải giai đoạn trước được giữ nguyên.

## 1. Đầu vào vật lý

| Nhóm | Giá trị dùng trong V1 | Nguồn |
| --- | --- | --- |
| Kiểu máy và vận hành | SPMSM rotor trong, 18 rãnh, 4 cực, 1500 rpm, trục ngang | Basic_Model.mot |
| Stator | Ø140/80 mm, chiều dài lá thép 90 mm, rãnh sâu 18 mm, răng rộng 7 mm, tiết diện rãnh 171.416 mm² | .mot và API hình học Motor-CAD |
| Rotor và nam châm | Ø78 mm tại mặt ngoài nam châm, rotor dài 90 mm, khe không khí 1 mm; nam châm dày 4 mm, dài 90 mm, mỗi cực phủ 70° cơ | .mot, kiểm tra bán kính và cung trên DXF xuất từ bản sao mô hình |
| Trục, ổ và vỏ | Trục Ø45 mm ở giữa, Ø25 mm ở hai đầu; ổ Ø45 × 12 mm; vỏ Ø160 mm; chiều dài máy 220 mm; nắp dày 5 mm mỗi bên | .mot |
| Cuộn dây | Dây quấn chồng, đường kính đồng/dây có men 1.1168/1.1930 mm, hệ số lấp đầy đồng rãnh/đầu cuộn 0.5117/0.4535, liner 0.25 mm, hệ số thấm 0.8 | .mot |
| Chiều dài đồng | Phần tác dụng 2 × 90 mm mỗi vòng, tổng hai đầu 239.705 mm, đầu cuộn nhô 39.967 mm mỗi bên | .mot và kiểm tra MLT qua API |
| Tiếp xúc | Khe tương đương stator–vỏ 30 µm, nam châm–rotor và rotor–trục 5 µm, khe tương đương trong ổ 0.4 mm | Đầu vào khe trong .mot; xem JSON cho từng mặt lắp |
| Vật liệu | Al 168; thép lá 30; lớp xen lá 0.02723; đồng 401; men 0.22; resin 0.20; liner 0.14; nam châm 7.6; thép trục 52; thép ổ 30 W/(m·K). Hệ số xếp lá 0.97 | .mot |
| Áo nước | Kênh dọc trục, EGW 50/50, 4 L/phút, 65 °C; tiết diện kênh 59.304 mm², tổng chiều dài thẳng 4.050 m; đáy và nắp kênh dày 1.5 mm | .mot và API hình học |
| Môi trường | Không khí và môi trường bức xạ 40 °C, áp suất mực biển 101325 Pa, độ phát xạ 0.9, bức xạ trong khoang tắt theo thiết lập mô hình | .mot; áp suất chuẩn tại độ cao 0 |
| Nguồn nhiệt ở 1500 rpm | Đồng 286.6 W; gông stator 21.22 W; răng stator 13.54 W; nam châm 0.7006 W; rotor 0.8719 W; ma sát ổ và windage bằng 0 | Mục Losses_At_RPM_Ref và Loss_RPM_Ref trong .mot |

API được gọi trên bản sao mô hình để đọc tiết diện rãnh và hình học kênh. DXF dùng để kiểm tra mặt cắt rotor. V1 dùng dữ liệu vật lý, các bảng tính chất chất tải nhiệt theo nhiệt độ, và các nguồn nhiệt cố định ở điểm làm việc. Ma trận xuất, hệ số trao đổi nhiệt nội bộ và nhiệt độ dự báo của Motor-CAD không tham gia vào nghiệm V1. Sau khi lưu baseline, tổng nguồn và cách phân bổ đồng được kiểm tra với tệp nguồn đã xuất. Phần tác dụng nhận 122.915 W, mỗi đầu cuộn nhận 81.842 W, khớp giá trị từ ba nhóm cuộn dây trong bản xuất. [Ansys Housing Water Jacket Cooling Options](https://ansyshelp.ansys.com/public/Views/Secured/MotorCAD/v252/en/Motor-CAD_UG/MotorCAD/topics/housingwaterjacketcoolingoptions.html) · [Ansys Winding Output Data](https://ansyshelp.ansys.com/public/Views/Secured/MotorCAD/v252/en/Motor-CAD_UG/MotorCAD/topics/winding_electromagnetic_output.html)

## 2. Đọc và chọn công thức từ tài liệu

| Nguồn | Áp dụng và kiểm tra |
| --- | --- |
| **#6, Liang và cộng sự**, §II–III, Hình 1, phương trình (3)–(7), §IV | Bài báo phân biệt nhiệt độ trung bình của nút với hotspot cần một miền con có phân bố không gian. V1 dùng nhiệt độ đại diện từng phần, tách phần tác dụng và hai đầu. Ý tưởng dẫn nhiệt dị hướng được áp dụng bằng công thức nền–bao hai cấp và đường đồng dọc dây. Ước lượng bậc thấp của V1 vẫn giả thiết rãnh đồng nhất theo chiều chu vi và chiều trục. [DOI](https://doi.org/10.1109/TEC.2022.3158017) |
| **#11, Staton và Cavagnino**, §III, V–VII, phương trình (15)–(23) | Dùng \(D_h=4A/P\), \(Re=UD_h/\nu\) và Gnielinski (18)–(19) cho áo nước. Nhánh chảy tầng chữ nhật dùng (16), nối 2300–3000 bằng nội suy tuyến tính. Khe khí dùng số Taylor của §VII. Công thức Reynolds phải dùng độ nhớt *động học* khi tử số là \(U\delta\). Đường kính đặc trưng là \(2\delta\) khi đổi Nu thành \(h\), bảo toàn giới hạn dẫn nhiệt \(Nu=2\). Dùng Churchill–Chu cho vỏ trụ ngang và nắp gần tấm đứng, theo cách phân loại hình học của §III. [DOI](https://doi.org/10.1109/TIE.2008.922604) |
| **#13, Boglietti, Cavagnino và Staton**, §III.B–G, Hình 8 | Dùng cấu trúc lớp men–resin/khí–liner và khái niệm khe dẫn nhiệt tương đương. Khảo sát riêng độ thấm, tốc độ gió trong khoang và khe stator–vỏ. Các số liệu thực nghiệm trên động cơ thông gió trong bài phục vụ đánh giá độ nhạy, không được gán trực tiếp cho SPMSM áo nước. [DOI](https://doi.org/10.1109/TIA.2008.926233) |
| **#7, Tran và cộng sự**, §III.A, phương trình (12)–(17), tr. 62440–62441 | Nhận ý tưởng phân công suất đồng theo chiều dài và dùng dạng \(h=15(1+0.4v^{0.9})\) của (17) làm ước lượng cho khoang đầu máy. \(v\) tính bằng m/s, hệ số 0.4 mang đơn vị thực nghiệm tương ứng. Văn bản dẫn vào (16) nói về khe khí nhưng công thức dùng \(k_{\rm water}\), độ nhớt nước và \(D_h=2ab/(a+b)\) của ống chữ nhật. Đây là tương quan đối lưu chất lỏng trong ống, nên V1 thay bằng Taylor cho khe khí. [DOI](https://doi.org/10.1109/ACCESS.2025.3557500) |

## 3. Topology và cách đọc mạng

Mỗi nút rắn là một nhiệt độ đại diện. Các nhánh rắn và đối lưu trao đổi nhiệt hai chiều. Đường nước có một phương trình enthalpy hướng từ đầu vào đến đầu ra. Khe khí được chia theo diện tích có nam châm và vùng trống giữa các cực. Hai đầu máy có các nút riêng cho cuộn dây, không khí, nắp và ổ.

~~~mermaid
flowchart LR
    IW["Đồng tác dụng"] --- T["Răng stator"]
    IW --- Y["Gông stator"]
    T --- Y
    Y --- H["Vỏ"]
    T ---|Khe khí trên nam châm| M["Nam châm"]
    T ---|Khe giữa cực| R["Gông rotor"]
    M --- R
    R --- S["Trục"]
    H --- C["Coolant ra"]
    CI["Coolant vào · 65 °C"] -->|Enthalpy| C
    H --- A["Không khí ngoài · 40 °C"]
    H --- V["Môi trường bức xạ · 40 °C"]
    subgraph F["Phía trước"]
        EF["Đầu cuộn trước"] --- AF["Không khí trong khoang trước"]
        AF --- CF["Nắp trước"]
        BF["Ổ trước"] --- CF
    end
    subgraph B["Phía sau"]
        ER["Đầu cuộn sau"] --- AR["Không khí trong khoang sau"]
        AR --- CR["Nắp sau"]
        BR["Ổ sau"] --- CR
    end
    IW --- EF
    IW --- ER
    M --- AF
    M --- AR
    R --- AF
    R --- AR
    AF --- H
    AR --- H
    CF --- H
    CR --- H
    S --- BF
    S --- BR
    CF --- A
    CR --- A
    CF --- V
    CR --- V
    S --- A
~~~

### Giả thiết hình học và vật lý

- Lá thép được đồng nhất bằng mô hình song song trong mặt lá và nối tiếp qua bề dày. Từ \(k_\mathrm{steel}\), \(k_\mathrm{interlayer}\) và hệ số xếp lá suy ra **29.101 W/(m·K)** trong mặt và **0.882 W/(m·K)** theo trục. Với gông và nam châm dạng vành, bán kính đại diện dùng trung bình nhân hai biên, chia đôi điện trở logarit. Răng dùng tiết diện quy đổi \(N_\mathrm{slot}w_\mathrm{tooth}L_s\).
- Rãnh được thay bằng tiết diện chữ nhật có diện tích bằng diện tích rãnh API; chiều cao là chiều sâu rãnh trừ chiều sâu đầu răng. Trừ lớp liner dọc hai bên và đáy để có tiết diện bó dây. Toàn bộ dây dùng hệ số lấp đầy đang được chọn trong .mot. Nhiệt lượng đồng chia theo \(2L_s\) và MLT tổng hai đầu, phân bổ đều trước/sau. Hình học đầu dây là một vành có bán kính trong từ khe với bore và bán kính ngoài suy từ thể tích đồng, hệ số lấp đầy và chiều nhô. Cách này bỏ chi tiết chiều rộng C1/C2 và hình dạng các đầu nối.
- Dẫn nhiệt ngang bó dây dùng đồng có lớp men bọc trong nền resin/khí. Đặt \(k_\mathrm{blend}= (1-\phi)k_\mathrm{air}+\phi k_\mathrm{resin}\) với độ thấm \(\phi\) trong .mot. Công thức trụ hai chiều \(k_\mathrm{eff}=k_m(1+f\beta)/(1-f\beta)\), \(\beta=(k_i-k_m)/(k_i+k_m)\), được dùng hai lần. Cấp thứ nhất là lõi đồng trong men với \(f=(d_\mathrm{Cu}/d_\mathrm{wire})^2\); cấp thứ hai là dây bọc trong nền với \(f=f_\mathrm{Cu}(d_\mathrm{wire}/d_\mathrm{Cu})^2\). Kết quả rãnh **0.536 W/(m·K)**. Đây là xấp xỉ đồng nhất hóa hai chiều, chưa mô tả điểm tiếp xúc dây hoặc thể tích rỗng cục bộ. Chiều dài dẫn ngang hiệu dụng \(w/6\) và về đáy \(h/3\) dựa trên nghiệm bản phẳng sinh nhiệt đều với hai mặt đối xứng hoặc một mặt được làm nguội. Ghép đồng thời hai đường là xấp xỉ của V1.
- Kênh dọc trục được thay bằng một đường zíc zắc có **45 đoạn thẳng dài 90 mm**, từ \(4.050/0.090\), và bỏ phần diện tích khuỷu. Tiết diện chữ nhật tương đương giữ nguyên diện tích API. Chiều cao là bề dày vành vỏ trừ đáy và nắp, **7.0 mm**. Chiều rộng tương đương là **8.472 mm**, \(D_h\) khoảng **7.67 mm**. Hệ số trao đổi được tính với chiều dài phát triển 90 mm theo mỗi đoạn. Tương quan rối tại baseline dùng \(Re=6670\), \(Pr=11.58\), \(Nu=64.84\), \(h=3478\) W/(m²·K). Đây là vùng rối thấp; độ nhám khoảng 2.5 µm nhỏ so với \(D_h\), nên dùng ống trơn. Hiệu ứng khuỷu, chia lưu lượng và phát triển lại có thể làm thay đổi \(h\).
- V1 lấy tốc độ khí khoang bằng **0.30 tốc độ đầu rotor** vì thiếu vận tốc trung bình tại từng mặt. Kết quả \(h=25.38\) W/(m²·K) áp dụng cho các bề mặt trong khoang. Với khe khí trên nam châm, \(Ta=46.50\), gần ngưỡng chuyển sang xoáy; \(Nu=2.066\). Phần khe sâu giữa các cực dùng dẫn nhiệt vành khí tĩnh làm xấp xỉ điện trở cao. Khe lắp và khe hiệu dụng ổ dùng \(R=\delta/(k_\mathrm{air} A)\). Độ nhớt động học của không khí lấy từ quan hệ Sutherland và mật độ khí lý tưởng tại nhiệt độ màng. Các bề mặt bức xạ ngoài nhìn môi trường với hệ số góc hiệu dụng bằng 1.

## 4. Phương trình và điện trở

Với nhánh dẫn hoặc trao đổi nhiệt giữa hai nút, \(q_{ij}=(T_i-T_j)/R_{ij}\), dấu dương hướng từ nút ghi trước đến nút ghi sau. Tại mỗi nút tự do, tổng công suất ra bằng nguồn \(P_i\). Lập \(K_{ii}=\sum_j1/R_{ij}\), \(K_{ij}=-1/R_{ij}\), rồi xử lý các nút biên theo \(K_{FF}T_F=P_F-K_{FB}T_B\).

Dẫn phẳng dùng \(R=L/(kA)\). Dẫn theo bán kính dùng \(R=\ln(r_o/r_i)/(2\pi k L f)\), với \(f\) là phần chu vi. Đối lưu dùng \(R=1/(hA)\). Bức xạ dùng \(h_\mathrm{rad}=\varepsilon\sigma(T_s+T_\infty)(T_s^2+T_\infty^2)\) với nhiệt độ tuyệt đối. Với đối lưu tự nhiên, \(Ra=g\beta|T_s-T_\infty|L_c^3Pr/\nu^2\) và \(h=kNu/L_c\). \(L_c=D\) cho vỏ trụ và là chiều cao mặt nắp cho xấp xỉ tấm đứng. Tính chất không khí được đánh giá tại nhiệt độ màng. [Churchill–Chu cho trụ ngang, phương trình (1a)](https://www.mdpi.com/1996-1073/14/3/559) · [Churchill–Chu cho tấm đứng](https://doi.org/10.1016/0017-9310(75)90243-4)

Với áo nước, \(C_f=\dot m c_p\) và \(UA=1/(R_\mathrm{wall}+R_\mathrm{film})\). Từ nghiệm dòng nút với nhiệt độ thành đều, \(q=C_f(1-e^{-UA/C_f})(T_\mathrm{housing}-T_\mathrm{in})\). Để dùng nút \(T_\mathrm{out}\), nhánh vỏ–nước tương đương có \(R_\mathrm{out}=1/[C_f\,\mathrm{expm1}(UA/C_f)]\), ghép với \(q=C_f(T_\mathrm{out}-T_\mathrm{in})\). Nhánh enthalpy chỉ vào phương trình nút nước ra; biên nước vào có nhiệt độ ấn định. V1 cập nhật tính chất nước theo nhiệt độ trung bình vào/ra, các nhánh khí theo nhiệt độ màng và bức xạ theo nhiệt độ bề mặt. Giải lặp Picard với hệ số thư giãn 0.65, ngưỡng cập nhật \(10^{-10}\) °C. Ca này hội tụ sau 27 vòng.

| Nhánh hoặc cặp đối xứng | Thành phần điện trở | V1 (K/W) |
| --- | --- | ---: |
| Gông stator → vỏ | Nửa vành gông + tiếp xúc khe tương đương | 0.0317045 |
| Răng → gông stator | Nửa răng dẫn phẳng + nửa vành trong của gông | 0.0329862 |
| Đồng tác dụng → răng | Bó dây ngang + liner trên hai vách + khe liner | 0.0878104 |
| Đồng tác dụng → gông stator | Bó dây về đáy + liner đáy + khe liner | 0.785961 |
| Nam châm → răng | Nửa nam châm + đối lưu khe quay + nửa răng | 1.94112 |
| Gông rotor → răng qua vùng giữa cực | Nửa rotor + vành khí tĩnh + nửa răng | 35.7741 |
| Nam châm → gông rotor | Nửa nam châm + tiếp xúc + nửa rotor | 0.0443435 |
| Gông rotor → trục | Nửa rotor theo bán kính + khe lắp trục | 0.0266100 |
| Vỏ → coolant ra | Đáy kênh + màng đối lưu, quy đổi theo enthalpy dòng nút | 0.00103815 |
| Coolant ra → nhiệt độ coolant vào trong phương trình | \(1/C_f\) | 0.00406965 |
| Vỏ → không khí ngoài / môi trường bức xạ | Màng tự nhiên trụ / bức xạ | 2.13205 / 1.33290 |
| Đồng tác dụng → từng đầu cuộn | Dẫn dọc đồng tới trung điểm chiều dài đầu cuộn | 0.176990 |
| Đầu cuộn → không khí cùng phía | Dẫn ngang bó dây đầu cuộn + màng không khí | 1.50835 |
| Không khí khoang → vỏ / nắp cùng phía | Đối lưu trong khoang | 1.49331 / 2.12832 |
| Gông rotor / nam châm → mỗi khoang | Nửa chiều dài dẫn trục + đối lưu qua mặt đầu | 40.0528 / 62.6721 |
| Vỏ → từng nắp | Dẫn trục qua vỏ kim loại + khe lắp + lan nhiệt trong nắp | 0.306335 |
| Trục → từng ổ | Trục bậc + khe ghế lắp + vòng ổ + nửa khe hiệu dụng | 8.57496 |
| Từng ổ → nắp tương ứng | Nửa khe hiệu dụng + vòng ổ + khe ghế lắp + lan nhiệt trong nắp | 5.77741 |
| Mỗi nắp → không khí ngoài / môi trường bức xạ | Màng tấm đứng / bức xạ | 10.8718 / 7.57051 |
| Đầu trục lộ ra trước → không khí ngoài | Màng tự nhiên trên trụ | 61.6774 |

## 5. Đánh giá V1

### Nhiệt độ

| Đại lượng | V1 (°C) | Motor-CAD (°C) | V1 − Motor-CAD (°C) |
| --- | ---: | ---: | ---: |
| Vỏ | 66.419 | 66.739 | −0.320 |
| Gông stator | 75.356 | 75.330 | +0.027 |
| Nam châm | 81.297 | 79.700 | +1.596 |
| Gông rotor | 81.227 | 79.612 | +1.614 |
| Giữa trục | 81.157 | 79.315 | +1.843 |
| Trung bình đồng toàn bộ | 108.003 | 97.291 | +10.712 |
| Răng đồng nhất, trung bình C1/C2 để tham khảo | 82.849 | 80.615 | +2.234 |
| Nước ra, so với nút nước vùng active | 66.131 | 66.113 | +0.018 |
| Nút đồng nóng nhất, so với điểm nóng Motor-CAD | 112.749 | 101.663 | +11.086 |

Trên **sáu đại lượng đầu**, MAE **2.685 °C**, RMSE **4.535 °C**, sai số tuyệt đối lớn nhất **10.712 °C** ở nhiệt độ đồng trung bình. Các nhiệt độ bộ phận Motor-CAD lấy theo ID từ CSV gốc. Trung bình đồng V1 gia quyền theo thể tích đồng, tương đương gia quyền theo chiều dài khi tiết diện dây không đổi. Giá trị Motor-CAD 97.290684906 °C là kết quả API của đại lượng tổng hợp toàn cuộn dây. Nếu thêm trung bình hai nút răng C1/C2 làm đại diện chẩn đoán, MAE **2.621 °C**, RMSE **4.283 °C**. Hai nút Motor-CAD gốc ở **79.243** và **81.987 °C**; V1 chỉ có một nhiệt độ răng. Giá trị **112.749 °C** đại diện đồng trung bình ở từng đầu cuộn. So sánh với điểm nóng 101.663 °C cho biết dấu hiệu sai số của V1, nhưng cặp này bị loại khỏi MAE và RMSE vì đại lượng vật lý khác nhau.

### Dòng nhiệt và độ nhạy

V1 truyền **281.88 W** từ gông stator ra vỏ. Từ tổng **322.932500 W**, áo nước mang đi **277.858730 W**, đối lưu ngoài mang đi **18.064411 W** và bức xạ ngoài **27.009359 W**. Nước tăng **1.130789 °C** với \(C_f=245.721191\) W/K. Sai số cân bằng toàn mạng là **1.36e−10 W**, và số dư nút lớn nhất **6.46e−11 W**. Trong mạng tham chiếu Motor-CAD, nước nhận khoảng **273.32 W**. Kênh, vỏ và cân bằng toàn mạng đều cho xu hướng phù hợp, trong khi điện trở ở các đường nhiệt nội bộ chi phối nhiệt độ cuộn dây.

Mỗi đầu cuộn sinh **81.84 W**, trong đó V1 đưa **62.53 W** về phần tác dụng dọc đồng và **19.32 W** sang khoang khí. Phần tác dụng truyền **214.47 W** sang răng và **33.50 W** sang gông. Dòng nhiệt lớn qua bó dây khiến giả thiết tiếp xúc dây, chất lượng thấm, mặt truyền nhiệt qua liner và phần dẫn dọc đầu cuộn ảnh hưởng mạnh đến nhiệt độ đồng. Trong V1, cách gộp hình học đầu cuộn và khoang khí cũng làm mất các đường truyền cục bộ từ mặt đầu dây sang nắp và vỏ.

| Thay đổi từng biến sau baseline | ΔT đồng trung bình (°C) | ΔT gông stator (°C) |
| --- | ---: | ---: |
| Tốc độ khí khoang 0.15× / 0.60× tốc độ đầu rotor, so với 0.30× | +1.09 / −1.79 | +0.18 / −0.30 |
| Độ thấm rãnh 0.60 / 1.00, so với 0.80 | +2.55 / −1.71 | −0.06 / +0.04 |
| Khe tiếp xúc stator–vỏ 15 / 45 µm, so với 30 µm | −3.19 / +3.10 | −3.59 / +3.49 |
| Lưu lượng áo nước 3 / 5 L/phút, so với 4 | +0.44 / −0.26 | +0.44 / −0.26 |

Kết quả độ nhạy không được dùng để thay tham số V1. Khe stator–vỏ có thể đổi nhiệt độ đồng vài độ, nhưng đồng thời dịch chuyển gông, vốn đã sát với Motor-CAD. Thay đổi riêng lưu lượng cho hiệu ứng nhỏ ở dải khảo sát. Chênh lệch đồng do đó nhiều khả năng xuất phát từ kết hợp các đường truyền nhiệt giữa khe rãnh, đầu cuộn và khoang khí. Chênh lệch nam châm và trục còn phụ thuộc vào trở nhiệt tương đương của ổ, điều kiện tiếp xúc trục và mô hình khe khí gần ngưỡng xoáy Taylor. Cả V1 và Motor-CAD hiện là dự báo, cần số đo trên máy để xác nhận độ chính xác vật lý.

## 6. Bước nghiên cứu tiếp theo

Ưu tiên kiểm tra độc lập trở nhiệt bó dây–răng bằng mẫu rãnh hoặc thử nhiệt DC có vị trí đo rõ ràng. Từ hình học dây và slot chính xác hơn, tách hai lớp C1/C2, đường ra vách và đáy rãnh, đồng thời kiểm tra dẫn dọc theo từng bó dây vào đầu cuộn. Đo nhiệt độ đầu cuộn và nắp, hoặc dùng CFD khoang đầu cho một vài tốc độ, để kiểm tra giả thiết tốc độ khí. Đo chênh nhiệt nước vào/ra cùng lưu lượng để xác nhận cân bằng hệ thống áo nước. Dùng một miền dẫn nhiệt xác lập nhỏ cho đầu cuộn hoặc rãnh nếu cần đánh giá hotspot theo phương pháp của bài #6.

Các công thức dẫn, đối lưu, bức xạ và cách lập ma trận có thể chuyển sang topology tùy chỉnh khi có đủ hình học, vật liệu, tổn hao và điều kiện biên. Hàm dựng mạng hiện mô tả rotor trong, nam châm bề mặt và áo nước của Basic_Model. Với một topology khác, cần dựng lại các mặt tiếp xúc, nhánh theo hình học và cách phân bổ nguồn. Bộ giải cân bằng nút và định dạng đầu vào vật lý có thể dùng tiếp.

## Research Direction and Decision to Retain V1

### Lý do giữ V1

Nghiên cứu chủ động dừng phát triển mô hình ở **V1** trong giai đoạn hiện tại để tập trung vào việc học và hiểu mô hình. V1 được giữ làm **baseline giải tích chưa hiệu chỉnh**. Quyết định này phản ánh mục tiêu nghiên cứu và thứ tự ưu tiên học tập.

Mục tiêu ban đầu là kiểm tra liệu có thể tự dựng một LPTN từ hình học, vật liệu, phân bố tổn hao, điều kiện làm mát, nguyên lý truyền nhiệt và tài liệu công bố. Với bài toán chuẩn SPMSM Basic_Model, V1 đã chứng minh tính khả thi của cách tiếp cận này bằng **19 nút và 35 nhánh** có cơ sở vật lý. Ma trận nhiệt nội bộ Motor-CAD chỉ phục vụ bài toán kiểm chứng bộ giải ở giai đoạn 1. V1 dùng đầu vào vật lý để dựng topology và tính điện trở từng nhánh.

Ở điểm làm việc đã khảo sát, mạng V1 có ít nút hơn mạng Motor-CAD **185 nút** và cho xu hướng nhiệt độ tương đồng ở các bộ phận chính ngoài cuộn dây. Áo nước mang đi khoảng **277.86 W** trong V1 và **273.32 W** trong Motor-CAD, với cùng tổng nguồn nhiệt **322.93 W**. Nhiệt độ đồng trung bình của V1 cao hơn Motor-CAD khoảng **10.7 °C**. Chênh lệch này là một giới hạn định lượng cần giữ trong đánh giá V1. Khả năng dựng mạng, giải cân bằng nút và truy vết các đường truyền nhiệt đã được xác lập cho bài toán chuẩn này.

Motor-CAD cũng dùng LPTN với các giả thiết mô hình hóa và tương quan thực nghiệm. Giá trị Motor-CAD được dùng làm chuẩn đối chiếu giữa hai mô hình. Độ chính xác vật lý cần được đánh giá bằng mô phỏng độc lập có độ trung thực cao hơn hoặc số đo thực nghiệm. Vì vậy, việc giảm sai lệch so với Motor-CAD đơn thuần được xếp sau mục tiêu hiểu mô hình và kiểm chứng độc lập.

### Triết lý mô hình hóa cho các giai đoạn tiếp theo

1. Dựng một LPTN vật lý tương đối đơn giản từ các nguyên lý truyền nhiệt cơ bản.
2. Đối chiếu với FEA nhiệt, CFD hoặc số đo thực nghiệm khi có dữ liệu phù hợp.
3. Xác định các vùng có gradient nhiệt lớn, điểm nóng (hotspot), mật độ dòng nhiệt tập trung hoặc đường truyền nhiệt chưa được mô tả đầy đủ.
4. Tinh chỉnh có chọn lọc bằng cách thêm nút ở vùng cần phân giải, cải thiện công thức giải tích hoặc dùng hệ số hiệu chỉnh có cơ sở vật lý.
5. Kiểm chứng mô hình đã tinh chỉnh ở các điểm làm việc độc lập và với các biến thể hình học.

Tiêu chí lựa chọn độ chi tiết là khả năng biểu diễn đường truyền nhiệt chi phối, chi phí tính toán, khả năng giải thích kết quả và tính chuyển giao sang cấu trúc máy khác. Số nút được quyết định theo các mục tiêu đó.

### Mục tiêu học tập của người nghiên cứu

Trong giai đoạn đầu, coi chương trình Python V1 như một **hộp đen đang hoạt động**. Sau đó, đọc mã và tài liệu song song, lần theo từng thông số đầu vào, điện trở nhánh, phương trình cân bằng và bước lặp đến kết quả nhiệt độ. Trọng tâm học tập gồm:

- Topology của mạng nhiệt và cơ sở vật lý của từng liên kết.
- Dẫn nhiệt, đối lưu, bức xạ và điện trở nhiệt tiếp xúc.
- Độ dẫn nhiệt tương đương và dị hướng, gồm đồng nhất hóa bó dây và chồng lá thép.
- Trao đổi nhiệt qua khe khí, trong khoang đầu cuộn và trong kênh chất tải nhiệt.
- Phân bổ tổn hao theo bộ phận và chuyển tổn hao thành nguồn nhiệt nút.
- Cân bằng năng lượng tại nút, cách lập ma trận và áp dụng điều kiện biên.
- Quy trình giải phi tuyến ở trạng thái xác lập, gồm cập nhật thông số phụ thuộc nhiệt độ và kiểm tra hội tụ.

Dùng mã V1, các bảng thông số và các bài báo đã rà làm tài liệu thực hành. Ghi chú tài liệu xuyên suốt quá trình học, gồm giả thiết, phạm vi áp dụng của công thức và câu hỏi cần kiểm chứng thêm.

### Lộ trình nghiên cứu cập nhật

| Giai đoạn | Nội dung | Trạng thái |
| --- | --- | --- |
| 1 | Kiểm chứng bộ giải xác lập độc lập bằng mạng Motor-CAD gốc 185 nút | Hoàn thành |
| 2 | Phát triển LPTN giải tích độc lập V1 với 19 nút | Hoàn thành |
| 3 | Hiểu nguyên lý vật lý và cách triển khai toán học trong V1 | **Ưu tiên hiện tại** |
| 4 | Đối chiếu với FEA nhiệt bằng FEMM, Ansys Workbench hoặc công cụ số phù hợp | Dự kiến |
| 5 | Tinh chỉnh mô hình vật lý có chọn lọc theo các giới hạn được xác định | Khi cần |
| 6 | Mô hình hóa và kiểm chứng bài toán nhiệt quá độ | Dự kiến |
| 7 | Ghép điện từ–nhiệt hai chiều (bidirectional electromagnetic–thermal coupling) | Dự kiến |
| 8 | Áp dụng cho các topology máy điện tùy chỉnh, kể cả cấu trúc Motor-CAD chưa hỗ trợ | Dự kiến |
| 9 | Tổng quan tài liệu, xác định khoảng trống nghiên cứu và phát triển các hướng đóng góp tiềm năng | Dự kiến, dựa trên ghi chú tích lũy từ các giai đoạn trước |

### Quy ước cho những lần phát triển tiếp theo

Giữ nguyên V1 làm baseline giải tích chưa hiệu chỉnh. Việc khởi động V2, thêm nút nhiệt, hiệu chỉnh tham số hoặc thay đổi công thức vật lý chỉ bắt đầu khi người nghiên cứu yêu cầu rõ ràng. Mỗi thay đổi tương lai cần dựa trên hiểu biết về cơ chế truyền nhiệt, đối chiếu số độc lập, dữ liệu thực nghiệm hoặc một yêu cầu nghiên cứu cụ thể. Mức khớp với Motor-CAD là một chỉ số đối chiếu trong tập bằng chứng đó.

Mục này ghi lại quyết định và ưu tiên hiện hành của dự án để Codex, ChatGPT và các trợ lý nghiên cứu khác tiếp tục công việc từ đúng trạng thái. Các đề xuất kỹ thuật ở phần trước là tài liệu tham khảo cho những giai đoạn phù hợp.
