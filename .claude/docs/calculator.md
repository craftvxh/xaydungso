# Tính toán

Người dùng duyệt 01/12/2026, chỉ cho module này. Thay thao tác tay trong sheet `tinhtoan`.
Kết quả là **tham chiếu theo bảng tính**, không phải kiểm tra đầy đủ sự phù hợp pháp luật.

Nguồn: sheet `tinhtoan` của `Thông tin cấp phép xây dựng.xlsx`. Yêu cầu ghi tên file có "(1)" nhưng
không tìm thấy; người dùng xác nhận dùng file này (01/12/2026). File chỉ được đọc khi phát triển;
ứng dụng không đọc Excel cho chức năng này.

## Công thức (`domain/calculator.py`, toàn bộ bằng `Decimal`)

| Kết quả | Công thức | Ô nguồn | Hiển thị |
|---|---|---|---|
| Mật độ xây dựng tối đa | nội suy tuyến tính Bảng 2.8 | C14 | 2 số lẻ, % |
| Diện tích xây dựng tối đa | lô đất × mật độ tối đa (chưa làm tròn) | C15 | tối đa 3 số lẻ, m² |
| Diện tích xây dựng | diện tích tầng 1 (nhóm đầu, một tầng) | D18 | tối đa 3 số lẻ, m² |
| Tổng diện tích sàn | Σ diện tích × số tầng | C18 | tối đa 3 số lẻ, m² |
| Số tầng | Σ số tầng | C17 | số nguyên |
| Hệ số sử dụng đất | tổng diện tích sàn ÷ lô đất | C19 | 4 số lẻ |
| Mật độ xây dựng | diện tích xây dựng ÷ lô đất | C20 | 2 số lẻ, % |
| Tổng chiều cao công trình | Σ chiều cao × số tầng + mái + nền | C21 | tối đa 3 số lẻ, m |

Bảng 2.8 (QCVN 01:2021/BXD, nhà ở riêng lẻ), theo hàng 6–7 của sheet:

| Lô đất (m²) | ≤ 90 | 100 | 200 | 300 | 500 | ≥ 1000 |
|---|---|---|---|---|---|---|
| Mật độ tối đa (%) | 100 | 90 | 70 | 60 | 50 | 40 |

Hệ số sử dụng đất không quá **7 lần** (ghi chú B8). Bằng giới hạn là đạt.

## Quyết định triển khai

- Sheet tính cả năm đoạn nội suy để người dùng chọn cột; ứng dụng tự chọn đoạn chứa diện tích lô.
- Các ô tổng C16, C17, C18, C21 trong sheet là số cố định; ứng dụng cộng thật theo nhóm tầng.
- Làm tròn half-up, chỉ khi hiển thị; so giới hạn bằng số chưa làm tròn. Dấu chấm thập phân,
  không phân cách hàng nghìn.
- Đọc số bằng `parse_number` của Trích xuất tọa độ: nhận dấu chấm hoặc phẩy, từ chối số mơ hồ
  (`98.575` → ghi `98.5750`). Riêng `0.450` được nhận vì không thể là hàng nghìn. Tối đa 15 ký tự.
- Diện tích và chiều cao tầng > 0; mái, nền ≥ 0 nhưng không để trống (không tự coi là 0). Số tầng của
  nhóm là số nguyên 1–999 (giới hạn kỹ thuật). Luôn có ít nhất một nhóm; nhóm đầu bắt đầu ở tầng 1.
- Mỗi kết quả hiện ngay khi đủ dữ liệu của riêng nó; thiếu hoặc sai thì hiện "—".
- Vượt giới hạn chỉ cảnh báo, không chặn. Sao chép khi đủ 8 kết quả; cảnh báo được chép kèm.
- Trên màn hình, "Số tầng" hiện là "Tổng số tầng", "Tổng chiều cao công trình" là "Chiều cao công trình", cột nhập
  là "Số tầng trong nhóm" (02/12/2026). Văn bản sao chép giữ nhãn cũ.
- Không lưu, không có lịch sử, không đọc hồ sơ, không đổi schema. Nút **Nhập lại** hỏi trước.
- Bố cục màn hình: [ui.md](ui.md#tính-toán-presentationcalculator_pagepy) (bố cục dọc từ 02/12/2026; công thức và văn bản sao chép không đổi).

Phần nhập/kiểm tra/định dạng: `domain/calculator_form.py`. Trang: `presentation/calculator_page.py`.
Test: `tests/test_calculator.py`, `tests/test_calculator_ui.py`.

## Chưa có đặc tả (TBD)

- Diện tích xây dựng khi tầng trên đua ra rộng hơn tầng 1, ban công, ô văng. Sheet ghi mục 3 là "Diện tích
  tối đa trên 1 sàn" nhưng chưa rõ có áp dụng cho tầng trên không; hiện chỉ so diện tích tầng 1.
- Tầng hầm, bán hầm, lửng, tum, tầng kỹ thuật: có tính vào số tầng, diện tích sàn, hệ số hay không.
- "Nền", "Mái" và mốc đo chiều cao; giới hạn số tầng và chiều cao theo quy hoạch, lộ giới.
- Cột "Cũ" (phần hiện hữu, cải tạo) trong sheet: không có giá trị hay công thức, chưa triển khai.
- Loại công trình khác nhà ở riêng lẻ; các điều kiện khác của quy chuẩn; quy định địa phương.
- Quy tắc làm tròn khi ghi vào văn bản; dấu phẩy hay dấu chấm thập phân khi sao chép.

## Chưa kiểm chứng

Giá trị bảng được chép từ sheet, **chưa đối chiếu** với văn bản QCVN chính thức. Chưa được người dùng
nghiệm thu với hồ sơ thật; chưa build lại `.exe`.
