# Giao diện — Hướng dẫn thiết kế

PyQt6 + **PyQt6-Fluent-Widgets** (`qfluentwidgets`), phong cách Windows 11. Thiết kế chi tiết
lấy từ các bản Stitch người dùng cung cấp; component theo **Design System v2.0** (người dùng duyệt 02/12/2026). Mỗi trang cần
người dùng nghiệm thu trên Windows.

## Nguyên tắc chung

- Không đặt SQL, quy tắc nghiệp vụ hay ghi file trong widget; tác vụ I/O chạy ngoài Qt event
  loop (`presentation/tasks.py`). Lỗi lưu SQLite và lỗi ghi Excel được báo riêng.
- Dùng layout, không định vị cố định; chữ tiếng Việt hiển thị đúng Unicode.
- Form giữ dữ liệu khi kiểm tra hoặc lưu thất bại; không đóng khi đang lưu.
- Mọi thao tác xóa vĩnh viễn, hủy lịch hay bỏ thay đổi cần xác nhận.
- Không dựng UI cho phần chưa có dữ liệu/quy tắc (Word, loại công trình, bản đồ quy hoạch,
  bộ lọc nâng cao, nhật ký xử lý…).

## Design System v2.0

Bốn lựa chọn đã chốt: Solid Selection sidebar, Icon Accent Card, Minimal Table, Outline Chip. Chỉ đổi
component; bố cục, dữ liệu và hành vi giữ nguyên.

- **Một nguồn token:** `COLORS`, `TONES`, `TYPE`, `BUTTONS` trong `presentation/theme.py`. Trang không ghi mã màu
  (test chặn); dùng `@token` trong QSS hoặc `COLORS[...]`.
- **Nút và ô nhập:** `style_controls(trang)` áp dụng theo loại widget: `PrimaryPushButton` chính, `PushButton` phụ,
  nút trong suốt bậc ba; cao 36. Biến thể khác gọi `style_button` trước (`soft` cho xóa, `danger` trong hộp xác
  nhận, `compact` trong bảng). Ô sai: `refresh_style(edit, wrong=True)`.
- **`presentation/components.py`:** `PageHeader`, `StatCard`, `OutlineChip`, `DotStatus`, `EmptyState`,
  `minimal_table()` (kèm `MinimalDelegate`), `cell_holder()`. Chỉ hiển thị, không có nghiệp vụ.
- **Sidebar:** `SolidNavItem` trong `shell.py`, cao 40, icon 20; Tab + Enter/Space dùng được. Thu gọn 48px (Fluent
  ghi cứng, không phải 56). Badge 0 luôn ẩn; badge hồ sơ màu nhấn để nổi trên mục đang chọn.
- **Trạng thái:** chip viền cho hồ sơ/lịch/file; chấm tròn cho trạng thái hệ thống (nhắc nền, kết nối, đồng bộ).
- **Trạng thái trống** phân biệt "chưa có dữ liệu" với "không tìm thấy".
- Giữ dòng `feedback` của trang thay cho InfoBar vì `closeEvent` ghi vào đó.

## Màu, chữ, icon, chuyển động

- **Theme sáng cố định**, không theo dark mode Windows, tắt Mica. Nền trang `#faf8f5`, thanh bên và thanh tiêu đề `#f0ebe3`, thẻ và
  bảng nền trắng, chữ `#292524`, chữ phụ `#57534e`, đường kẻ `#e7e1d8`. Màu chủ đạo, nút chính
  `#44403c`; màu nhấn `#b45309` cho vạch mục đang chọn, ô đang nhập, vạch mục form. Badge: chưa hoàn thành vàng (`#fef3c7`/`#b45309`),
  hoàn thành xanh lá (`#dcfce7`/`#15803d`), lỗi/quá hạn đỏ (`#fee2e2`/`#b91c1c`).
  Token màu: `COLORS` trong `presentation/theme.py`.
- `presentation/theme.py` ép nền trắng/chữ tối cho widget thường; widget có thiết kế riêng dùng
  `styled()` hoặc thuộc tính `xdsStyled` để giữ style của mình.
- **Chữ:** một nơi khai báo trong `presentation/theme.py` — `FONT_FAMILIES` (Segoe UI),
  `MONO_FAMILIES` (Consolas) và thang cỡ `TYPE`; QSS dùng token `@font`, `@mono`, `@fs_*`, code
  Python dùng `ui_font()` / `mono_font()` / `set_mono()`. Không ghi cứng tên font hay `px`.
  Thang cỡ: tiêu đề trang 22/600 · tiêu đề hộp thoại, khung, mục 16/600 · số thống kê 28/600 ·
  nội dung, nút, ô nhập, bảng 13 · chữ phụ 12 · chip, badge, nhãn in hoa 11 · mã/ngày giờ 12.
  Consolas cho mã hồ sơ ở mọi nơi và ngày giờ trong bảng/lịch nhắc (khung chi tiết hồ sơ và ô
  nhập giữ Segoe UI vì hẹp).
- **Logo:** `presentation/logo.svg` (người dùng cung cấp, tô navy `#1d2b3e`) cho thanh tiêu đề (18px trước tên app), cửa sổ, thanh tác vụ
  (AppUserModelID `xaydungso` gán riêng cho cửa sổ trong `presentation/taskbar.py`, vì Python bản Store bỏ qua ID của tiến trình; logo có nền trắng dưới phần rỗng để nổi trên thanh tác vụ tối) và Alt+Tab; file `.exe` dùng `packaging/xaydungso.ico`, tạo lại bằng
  `uv run python packaging/make_icon.py` sau khi đổi logo.
- **Icon:** Fluent UI System Icons của Microsoft (20px regular, MIT) trong `presentation/icons/`
  kèm `LICENSE`, dùng qua `presentation/icons.py` (`Icon.X`); tô màu bằng `colored_icon()`.
  Không dùng `FluentIcon` của qfluentwidgets.
- **Ô tick:** 16px, bo 4px, màu chủ đạo khi chọn (bảng: `CompactCheckDelegate`; widget:
  `compact_checkbox`). Bấm vào cột ô tick chỉ đánh dấu, không chọn dòng.
- **Chuyển động** (`presentation/motion.py`, ~180 ms ease-out): khung chi tiết trượt mở, thanh
  thao tác hàng loạt mở dần, hộp thoại hiện dần và nhích lên. Chỉ hiệu ứng khi hiện; ẩn tức thì.
- **Hộp xác nhận** `ConfirmBox` (`presentation/confirm.py`): chỉ hiện thẻ hộp thoại, phía sau làm
  mờ nhẹ bằng lớp `#292524` ~30%; nút nguy hiểm màu đỏ; nút an toàn được focus sẵn.
- **Hộp thoại nhập liệu** dùng khung chung `presentation/card_dialog.py`: thẻ bo góc không viền
  hệ thống, tiêu đề có icon và nút đóng, kéo ở thanh tiêu đề, chân có Hủy / Lưu.

## Khung cửa sổ (`presentation/shell.py`)

- `FluentWindow` 1280 × 800 lúc mở, **giữa màn hình** (vùng làm việc của màn hình đang có chuột; màn hình nhỏ thì giữ thanh tiêu đề trong màn hình). Thanh tiêu đề "Xây Dựng Số - Giải pháp chuyển đổi số",
  thanh tiêu đề và thanh điều hướng nền `#f0ebe3`; không có dòng logo trong thanh điều hướng.
- Mục: **Tổng quan**, **Quản lý hồ sơ**, **Nhắc nhở**, **Trích xuất tọa độ** ([đặc tả](coordinates.md)), **Tính toán** ([đặc tả](calculator.md)), và **Cài đặt** ở đáy. Badge: số hồ sơ chưa
  hoàn thành (Quản lý hồ sơ), số lịch nhắc hôm nay (Nhắc nhở, màu đỏ); ẩn khi bằng 0.
- **Khay hệ thống** (`presentation/tray.py`, người dùng duyệt 19/11/2026): icon logo khi app đang
  mở. Nút X ẩn cửa sổ xuống khay, không hiện thông báo (người dùng chọn); **nhấp đúp** icon
  hoặc menu chuột phải **Mở** để mở lại; **Thoát** đóng hẳn (menu chỉ có chữ, không icon) (vẫn chặn khi đang xử lý
  dữ liệu). Nhấp một lần không làm gì. Không có khay thì X đóng như cũ. Nhắc nền là tiến trình
  riêng, không bị ảnh hưởng.
- **Một cửa sổ mỗi người dùng** (`presentation/single_instance.py`, `QLocalServer`): mở app lần nữa
  chỉ hiện lại cửa sổ đang chạy (kể cả đang ẩn ở khay) rồi thoát. Launcher VBS ghi
  `launcher-2.log` khi `launcher.log` đang bị bản đang chạy giữ.

## Tính toán (`presentation/calculator_page.py`)

Hai khung như Trích xuất tọa độ: thông số (danh sách nhóm tầng cuộn riêng) và kết quả. Ô sai viền
đỏ, có tooltip; ô chưa nhập chỉ nêu tên. Thông báo rút gọn (5 ô thiếu, 2 lỗi đầu) để không chiếm
chỗ danh sách tầng. Giá trị vượt giới hạn màu đỏ. Mật độ xây dựng và Hệ số sử dụng đất nổi bật, sáu kết quả còn lại là
danh sách; cột nhập ghi "Số tầng trong nhóm". Icon `Icon.CALCULATOR`; Trích xuất tọa độ dùng `Icon.SCAN`.

## Tổng quan

Xem [Dashboard](dashboard.md#tổng-quan-dashboard): 4 thẻ, bảng Hồ sơ cần chú ý, thẻ lịch sắp tới.

## Quản lý hồ sơ (`presentation/pages.py`, `record_widgets.py`)

- Tiêu đề có ô icon + **Mở sổ Excel / Tải lại / Thêm hồ sơ**. Thanh công cụ: ô tìm kiếm, bộ lọc
  trạng thái dạng segmented kèm số lượng, tổng số hồ sơ đang hiển thị.
- Bảng (thứ tự người dùng chọn): ô tick, mã, họ tên, số điện thoại, địa chỉ, ngày tiếp nhận,
  hạn xử lý, ngày hẹn trả, giao nhận, trạng thái (chip viền). Không kẻ cột; cuộn ngang khi bảng
  rộng hơn khung, phần dư chia cho Họ tên / Địa chỉ khi khung rộng hơn; kéo được độ rộng cột.
  Hạn đã qua của hồ sơ chưa hoàn thành hiển thị đỏ đậm. Phân trang 14 dòng; tìm kiếm/đổi bộ lọc
  về trang 1.
- Tick nhiều dòng → thanh hàng loạt **Hoàn thành / Chưa hoàn thành / Xóa / Bỏ chọn**.
- Khung **Chi tiết hồ sơ** (chỉ đọc) chỉ mở khi chọn một dòng, đóng bằng X: Thông tin hồ sơ;
  Quy trình & thời gian xử lý (nhãn Còn N ngày / Hôm nay / Quá hạn); Kết quả & tình trạng;
  **Sửa hồ sơ** và chuông (tạo lịch nhắc) ở trên, **Xóa hồ sơ** tách riêng ở đáy. Nhấp đúp dòng để sửa.
- Hộp thoại **Thêm hồ sơ mới / Sửa hồ sơ** (`record_dialog.py`): 1. Thông tin người nộp & địa
  điểm; 2. Quy trình & thời gian xử lý (định dạng `dd/MM/yyyy HH:mm`); 3. Tình trạng thẩm định &
  kết quả (thẻ chọn trạng thái, đóng dấu Bản vẽ kỹ thuật / Giấy phép XD, giao nhận, người ký
  nhận, chữ ký) và Ghi chú. Quy tắc nhập: [CPXD](records.md#hồ-sơ-xây-dựng-cpxd--quy-tắc-và-workflow).

## Nhắc nhở (`presentation/reminders_page.py`)

- Tiêu đề + chip trạng thái nhắc nền; **Bật/Dừng nhắc nền**, **Cấu hình**, **Tạo nhắc nhở**.
  Ba thẻ Chờ gửi / Đã gửi / Gửi lỗi. Thanh công cụ: tìm kiếm, lọc trạng thái, sắp xếp
  Mới nhất/Cũ nhất, số lời nhắc, tải lại.
- Bảng: ô tick, mã hồ sơ, chủ đầu tư/công trình, kênh gửi (trạng thái từng kênh, lỗi ở tooltip),
  nội dung + báo trước/hạn, thời gian dự kiến, trạng thái, thao tác Sửa / Hủy / Xóa; thanh hàng
  loạt Xóa / Bỏ chọn; phân trang 14 dòng.
- Hộp thoại **Tạo / Sửa lịch nhắc** (`reminder_dialog.py`): A. hồ sơ liên quan, hạn xử lý, khoảng
  thời gian nhắc, ô thời điểm gửi dự kiến + giải thích; B. chọn mẫu thông báo + ô nội dung nhiều
  dòng; C. xem trước đúng nội dung worker gửi và hai kênh; ô Bật nhắc nền sau khi lưu.
- Màn hình **Cấu hình nội dung thông báo** (`templates_page.py`, mở từ nút Cấu hình, không có mục
  riêng trên thanh điều hướng): danh sách mẫu + tìm kiếm; trình sửa (tên, nội dung, gạch đầu
  dòng, đường kẻ, emoji, chèn biến), đặt mặc định, xem trước Telegram/Windows Toast với dữ liệu
  minh họa; Xóa mẫu / Hủy thay đổi / Lưu mẫu; hỏi trước khi bỏ thay đổi chưa lưu.
- Quy tắc: [Nhắc nhở](reminders.md#nhắc-nhở--quy-tắc-nghiệp-vụ).

## Cài đặt (`presentation/settings.py`)

Cột trái chọn **Dữ liệu (SQLite)**, **Telegram Bot**, **Sổ theo dõi Excel**; nội dung từng mục
trong [Cài đặt](settings.md). Hộp chọn file dùng Qt dialog trong ứng dụng.
