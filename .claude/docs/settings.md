# Cài đặt

Trang **Cài đặt** (đáy thanh điều hướng) quản lý cấu hình cho một người dùng trên máy.
Bố cục (refactor UI/UX 02/12/2026, thay bố cục 19/11/2026 `Cài đặt / <mục>` một mục mỗi lần): bốn khung
**Dữ liệu / Telegram / Sổ Excel / Ứng dụng** xếp dọc trong một vùng cuộn; cột trái liệt kê bốn mục — bấm thì cuộn tới khung đó,
cuộn tay thì mục đang xem được tô. Chữ rút gọn theo yêu cầu người dùng 02/12/2026: không có câu mô tả dưới tiêu đề;
giải thích cần thiết nằm ở tooltip. Rút gọn thêm theo yêu cầu cùng ngày: cột trái chỉ còn tên mục (bỏ dòng
phụ); bỏ nhãn "Tệp dữ liệu", "File làm việc", câu bấm Start (thành tooltip Chat ID), khung ghi chú Excel (thành tooltip ô
file); hai công tắc chỉ còn một dòng tên (giải thích ở tooltip); thẻ "Đã gửi hôm nay" thành "Hôm nay". Thông báo kết quả hiện ở cuối trang và được xóa khi bấm chọn mục.

## Dữ liệu (SQLite) — chỉ đọc

- Đường dẫn tệp `xaydungso.sqlite3` (không sửa được) và **Mở thư mục** dữ liệu.
- Thẻ: trạng thái kết nối, phiên bản SQLite, dung lượng tệp, tổng số hồ sơ, phiên bản dữ liệu
  (schema), kiểm tra toàn vẹn (`PRAGMA quick_check`); **Kiểm tra lại** và giờ kiểm tra gần nhất.
- Không sửa, di chuyển, sao lưu hay khôi phục database.

## Telegram Bot

- Chip: Chưa kiểm tra / Đang kết nối / Đã kết nối / Lỗi kết nối.
- Thẻ: thời gian phản hồi (đo ở lần Kiểm tra kết nối/Gửi thử gần nhất), số tin Telegram gửi
  thành công hôm nay (đếm từ lịch sử gửi), kênh nhận thông báo (tên cuộc trò chuyện từ getChat).
- **Bot Token** (che khi nhập, có nút hiện) và **Chat ID** phải nhập cùng nhau; để trống cả hai
  để dùng biến môi trường nếu có. Cấu hình đã lưu được ưu tiên hơn biến môi trường.
- Nút **Lấy Chat ID** cạnh ô Chat ID (khóa khi ô Bot Token trống): gọi `getUpdates` (không
  `offset`, không đánh dấu đã đọc) bằng token đang nhập, điền Chat ID của cuộc trò chuyện mới
  nhất đã nhắn cho bot (tin nhắn/nhóm/kênh, hoặc lúc thêm bot vào nhóm) và hiện tên vào thẻ
  kênh nhận. Chưa có tin nào → báo nhắn /start cho bot rồi bấm lại; bot dùng webhook (409) →
  báo nhập thủ công. Không tự lưu, không gửi tin; lỗi không lộ token.
- Token không ghi vào SQLite/log/repository; chỉ lưu bản mã Windows DPAPI theo tài khoản hiện
  tại trong `settings.json`. Ngoài Windows vẫn lưu được đường dẫn Excel nhưng không lưu token.
  Không chuyển file cấu hình chứa token sang tài khoản/máy khác.
  Tham khảo [Microsoft DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata).
- **Kiểm tra** gọi getMe/getChat, không gửi tin. **Gửi thử** gửi đúng một tin mỗi lần
  bấm. Cả hai dùng ô đang nhập, không tự lưu, không tự thử lại; hai nút bị khóa khi đang xử lý.
  Chat ID của chính bot bị từ chối; lỗi không lộ token. Test tự động dùng mock, không gửi thật.
- **Lưu** để lịch nhắc dùng cấu hình mới. Worker đọc lại cấu hình Telegram trước mỗi lần gửi,
  không cần khởi động lại; nếu đọc lỗi thì không gửi tới đích cũ.
- Công tắc **Nhắc nền cùng Windows** (bật mặc định từ lần mở app đầu tiên) tạo/xóa lối
  tắt Startup ngay khi gạt, không qua **Lưu**; trạng thái đọc lại khi mở trang. Chi tiết:
  [reminders.md](reminders.md#worker-nhắc-nền).

## Sổ theo dõi Excel

- Một file làm việc duy nhất; **Chọn file** để chọn file `.xlsx` có sẵn cùng mẫu 14 cột A–N.
  Mặc định dùng trực tiếp `templates/so_theo_doi.xlsx`. Đổi file áp dụng
  khi mở lại phần mềm; không tự tạo file mới hay xóa workbook cũ.
- Thẻ: Tự động cập nhật (luôn bật — ghi khi lưu/xóa hồ sơ), lần ghi file gần nhất (theo thời
  gian sửa file), số hồ sơ ứng dụng đã ghi vào file đó.
- **Mở file**, **Ghi lại ngay** (ghi lại toàn bộ hồ sơ, dùng khi lần ghi trước lỗi), **Lưu**.
- Luôn giữ dòng cũ, thêm/sửa theo mã. `excel_policy` chỉ để tương thích file cấu hình cũ và
  được chuẩn hóa về merge. Chi tiết: [Excel](excel.md#excel--ghi-một-chiều-vào-sổ-làm-việc-có-sẵn).

## Ứng dụng

Người dùng yêu cầu 02/12/2026. Công tắc **Chạy nền khi đóng cửa sổ** (mặc định bật, đúng hành vi
cũ): bật thì nút X ẩn ứng dụng xuống khay hệ thống; tắt thì nút X thoát hẳn như **Thoát** ở khay
(vẫn chặn khi đang xử lý dữ liệu). Áp dụng và lưu ngay khi gạt (`close_to_tray` trong
`settings.json`; file cũ không có khóa này coi là bật), không qua **Lưu**. Không ảnh hưởng nhắc
nền (tiến trình riêng). Máy không có khay hệ thống thì X luôn đóng như trước.

## Lưu cấu hình

`settings.json` trong thư mục dữ liệu, ghi qua file tạm và thay thế nguyên tử. `close_to_tray` lưu riêng bằng công tắc ở mục Ứng dụng. Lưu lỗi: giữ cấu
hình cũ và dữ liệu đang nhập, không báo thành công giả. Hai nút **Lưu** (mục Telegram và Excel)
cùng lưu toàn bộ cấu hình.

## Chưa có

Sao lưu hồ sơ, nhập Excel (ngoài phạm vi theo CLAUDE.md), nhật ký xử lý.
Số liệu trạng thái đọc qua `infrastructure/diagnostics.py` (chỉ đọc).
