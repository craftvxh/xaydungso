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

- **Một nguồn token:** `COLORS`, `TONES`, `TYPE`, `BUTTONS`, `RADII` trong `presentation/theme.py`. Trang không ghi mã màu
  (test chặn); dùng `@token` trong QSS hoặc `COLORS[...]`.
- **Bo góc (`RADII`, QSS `@r_*`):** hộp thoại 12; **mọi khung cấp trang 10** (thẻ thống kê, panel, bảng, thanh công
  cụ, Chi tiết hồ sơ); dải đầu/chân nằm trong khung viền 1px dùng giá trị `_in` (khung − 1); ô con trong khung,
  mục sidebar 8; nút, ô nhập, tooltip 6; ô tick 4. Chip/ô tròn giữ nửa chiều cao.
- **Lề và khoảng cách (refactor UI/UX 02/12/2026, lưới 8pt):** `SPACE` 4/8/12/16/24/32; `PAGE_MARGINS` 24 cho mọi
  trang; `PAGE_SPACING` 16 giữa đầu trang, thanh công cụ và vùng làm việc; `PANEL_GAP` 16 giữa các khung (kể cả thanh
  kéo splitter); `PANEL_PADDING` 16, `PANEL_SPACING` 12 trong khung; `ITEM_SPACING` 8 giữa control trong một hàng.
  Kích thước: `CONTROL_HEIGHT` 36, `NAV_ITEM_HEIGHT` 40, dòng bảng `ROW_HEIGHT` 44 (bảng Nhắc nhở hai dòng chữ: 56),
  đầu bảng `HEADER_HEIGHT` 40, khung Chi tiết `DETAIL_WIDTH` 380. Trang có nền trong suốt; nền `@bg` nằm ở khung nội
  dung của cửa sổ. Thanh công cụ trang là một hàng phẳng (không bọc thẻ). `PageHeader` luôn đặt tiêu đề trên cùng một dòng cao 36 (có hay không có dòng phụ) để tiêu đề không
  nhảy khi đổi trang. Dòng `feedback` của trang là `FeedbackLabel`: ẩn khi rỗng nên đáy các trang thẳng hàng. Nút
  trong ô bảng đặt sao cho chữ/icon thẳng với chữ tiêu đề cột.
- **Nút và ô nhập:** `style_controls(trang)` áp dụng theo loại widget: `PrimaryPushButton` chính, `PushButton` phụ,
  nút trong suốt bậc ba (`tertiary`: không nền, **có viền mảnh** `@border`, khi khóa viền `@border_subtle`); cao 36.
  Mọi nút trong các trang đều có viền; chỉ nút đóng (X) của hộp thoại dùng `ghost` (không nền, không viền). Các nút
  có viền đứng cạnh nhau cách 6 px (nút icon trong bảng 4 px). Biến thể khác gọi `style_button` trước (`soft` cho
  xóa, `danger` trong hộp xác nhận, `compact` trong bảng). Ô sai: `refresh_style(edit, wrong=True)`.
- **`presentation/components.py`:** `PageHeader`, `StatCard`, `OutlineChip`, `DotStatus`, `EmptyState`,
  `minimal_table()` (kèm `MinimalDelegate`), `cell_holder()`. Chỉ hiển thị, không có nghiệp vụ.
- **Sidebar:** `SolidNavItem` trong `shell.py`, cao 40, icon 20; Tab + Enter/Space dùng được. Rộng 220; thu gọn
  48px (Fluent ghi cứng, không phải 56). Nhóm **QUẢN LÝ** (Tổng quan, Quản lý hồ sơ, Nhắc nhở) và **CÔNG CỤ** (Trích
  xuất tọa độ, Tính toán) bằng `nav_group()`; nhãn nhóm ẩn khi thu gọn, mục thu gọn có tooltip (Fluent). Không có
  mục Hướng dẫn riêng trên sidebar (nút nằm ở từng tab, xem dưới). Badge 0 luôn ẩn; badge hồ sơ màu nhấn để nổi trên mục đang chọn.
- **Hướng dẫn (PDF):** nút phụ **Hướng dẫn** (`Icon.DOCUMENT`) đứng đầu nhóm nút trên `PageHeader` của từng tab,
  do `MainWindow._add_guides` gắn qua `guide_viewer.add_guide`. File cố định trong thư mục `guides/` ở gốc dự án
  (đóng gói kèm bộ cài): `tong_quan.pdf`, `ho_so.pdf`, `nhac_nho.pdf` (cả màn hình Cấu hình mẫu), `toa_do.pdf`,
  `tinh_toan.pdf`, `cai_dat.pdf`. Nút **luôn hiện**; thiếu file thì cửa sổ báo "Chưa có hướng dẫn cho tab này"
  kèm tên file cần chép. Người dùng tự soạn PDF.
  Bấm nút mở `GuideDialog` (khung `CardDialog`, "Hướng dẫn — <tab>"): các trang xếp dọc, chỉ vẽ trang đang/sắp
  hiện; chân hộp thoại có Thu nhỏ, Phóng to, Vừa chiều rộng, mức %, "Trang n / N" và Đóng. Zoom 50–300% (bước
  ×1,25; Ctrl + lăn chuột, Ctrl +/−), mặc định vừa chiều rộng và bám theo khi đổi cỡ cửa sổ cho đến khi người dùng
  zoom. File hỏng → trạng thái trống báo lỗi, không văng app. Chỉ xem: không in, tìm, sửa hay lưu.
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
  **Đổi trang trên thanh điều hướng hiện tức thì** (người dùng yêu cầu 02/12/2026: tắt hiệu ứng trượt từ dưới lên
  của Fluent vì trông giật). Mở trang thì Tổng quan, Nhắc nhở, Trích xuất tọa độ tải lại; bảng không dựng lại khi
  dữ liệu không đổi. Nhắc nhở chỉ tự tải
  mỗi 5 s khi đang hiện; Tổng quan giữ số liệu cũ trong lúc tải lại. Bóng hộp thoại là ảnh vẽ sẵn, không dùng
  `QGraphicsDropShadowEffect` (hiệu ứng này vẽ lại cả hộp thoại mỗi lần một ô nhập đổi).
- **Hộp xác nhận** `ConfirmBox` (`presentation/confirm.py`): chỉ hiện thẻ hộp thoại, phía sau làm
  mờ nhẹ bằng lớp `#292524` ~30%; nút nguy hiểm màu đỏ; nút an toàn được focus sẵn.
- **Hộp thoại nhập liệu** dùng khung chung `presentation/card_dialog.py`: thẻ bo góc không viền
  hệ thống, tiêu đề có icon và nút đóng, kéo ở thanh tiêu đề, chân có Hủy / Lưu.

## Khung cửa sổ (`presentation/shell.py`)

- `FluentWindow` 1280 × 800 lúc mở, **giữa màn hình** (vùng làm việc của màn hình đang có chuột; màn hình nhỏ thì giữ thanh tiêu đề trong màn hình). Thanh tiêu đề "Xây Dựng Số - Giải pháp chuyển đổi số",
  thanh tiêu đề và thanh điều hướng nền `#f0ebe3`; không có dòng logo trong thanh điều hướng. Các trang nằm trên
  một **khung nội dung** (`#xdsContent`, nền `@bg`) bo góc trên-trái 12, viền 1px trên và trái, không đổ bóng, sát
  thanh tiêu đề và thanh điều hướng. Thanh tiêu đề giữ 48 (chuẩn Fluent).
- Mục: **Tổng quan**, **Quản lý hồ sơ**, **Nhắc nhở**, **Trích xuất tọa độ** ([đặc tả](coordinates.md)), **Tính toán** ([đặc tả](calculator.md)), và **Cài đặt** ở đáy. Badge: số hồ sơ chưa
  hoàn thành (Quản lý hồ sơ), số lịch nhắc hôm nay (Nhắc nhở, màu đỏ); ẩn khi bằng 0.
- **Khay hệ thống** (`presentation/tray.py`, người dùng duyệt 19/11/2026): icon logo khi app đang
  mở. Nút X ẩn cửa sổ xuống khay, không hiện thông báo (người dùng chọn); **nhấp đúp** icon
  hoặc menu chuột phải **Mở** để mở lại; **Thoát** đóng hẳn (menu chỉ có chữ, không icon) (vẫn chặn khi đang xử lý
  dữ liệu). Nhấp một lần không làm gì. Không có khay thì X đóng như cũ. Nhắc nền là tiến trình
  riêng, không bị ảnh hưởng. Cài đặt → Ứng dụng → **Chạy nền khi đóng cửa sổ** tắt thì X thoát hẳn.
- **Một cửa sổ mỗi người dùng** (`presentation/single_instance.py`, `QLocalServer`): mở app lần nữa
  chỉ hiện lại cửa sổ đang chạy (kể cả đang ẩn ở khay) rồi thoát. Launcher VBS ghi
  `launcher-2.log` khi `launcher.log` đang bị bản đang chạy giữ.

## Tính toán (`presentation/calculator_page.py`)

Phụ đề "Mật độ xây dựng, hệ số sử dụng đất và chiều cao công trình". Bố cục dọc một cột (Horizontal Workspace,
người dùng yêu cầu 02/12/2026, thay hai khung 60:40), cả trang cuộn chung một thanh, không có vùng cuộn lồng:
1. **Thông số chung**: Diện tích lô đất (m²), Chiều cao mái (m), Chiều cao nền (m) trên một hàng, ba ô rộng bằng nhau.
2. **Thông số các tầng**: bảng tối giản (đầu bảng nền `@table_header`, dòng 44 kẻ ngang nhạt), cao theo số nhóm;
   **Thêm nhóm tầng** sát dòng cuối, bên phải `Tổng: N tầng` (ẩn khi chưa tính được). Tab đi lần lượt các ô.
3. Dòng "Cần nhập: …" (chữ phụ, không đỏ) và lỗi (đỏ) ngay dưới bảng tầng; ô sai viền đỏ, có tooltip.
   Thông báo rút gọn (5 ô thiếu, 2 lỗi đầu).
4. **Kết quả tính toán** + chấm "Tự động cập nhật": bốn `StatCard` trung tính (Mật độ xây dựng, Hệ số sử dụng đất,
   Tổng diện tích sàn, Chiều cao công trình) một hàng; trang hẹp hơn 760px thì 2 × 2.
5. **Chỉ tiêu chi tiết**: bốn kết quả còn lại dạng khóa–giá trị hai cột, giá trị căn phải, đậm. Cảnh báo giới hạn
   (vàng) dưới khung; giá trị vượt giới hạn màu đỏ.
6. Ghi chú phương pháp (icon thông tin, chữ phụ) rồi **Nhập lại** (phụ) và **Sao chép kết quả** (chính) căn phải.
Cột nhập ghi "Số tầng trong nhóm". Nút Hướng dẫn như các tab khác (`guides/tinh_toan.pdf`). Icon `Icon.CALCULATOR`; Trích xuất tọa độ dùng `Icon.SCAN`.

## Tổng quan

Xem [Dashboard](dashboard.md#tổng-quan-dashboard): 4 thẻ, vùng 65:35 với bảng Hồ sơ sắp đến hạn và lịch sắp tới.

## Quản lý hồ sơ (`presentation/pages.py`, `record_widgets.py`)

- Tiêu đề + phụ đề "Theo dõi hồ sơ cấp phép xây dựng", chỉ một nút **Thêm hồ sơ**. Thanh công cụ
  (hàng phẳng): ô tìm kiếm có nút xóa, hộp chọn trạng thái kèm số lượng (`Tất cả (40)`), khoảng
  trống, **Mở sổ Excel**, **Tải lại**. Không còn nhãn tổng số (đã có ở chân bảng và hộp chọn).
- Bảng (thứ tự người dùng chọn): ô tick, mã, họ tên, số điện thoại, địa chỉ, ngày tiếp nhận,
  hạn xử lý, ngày hẹn trả, giao nhận, trạng thái (chip viền). Kẻ cột mảnh như mọi bảng; cuộn ngang khi bảng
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

- Tiêu đề + phụ đề "Quản lý lịch và nội dung thông báo" + chip trạng thái nhắc nền; **Bật/Dừng
  nhắc nền**, **Cấu hình**, **Tạo nhắc nhở**. Ba thẻ Chờ gửi / Đã gửi / Gửi lỗi. Thanh công cụ
  (hàng phẳng): tìm kiếm có nút xóa, lọc trạng thái, sắp xếp Mới nhất/Cũ nhất, số lời nhắc, tải lại.
- Bảng: ô tick, mã hồ sơ, chủ đầu tư/công trình, kênh gửi (trạng thái từng kênh, lỗi ở tooltip),
  nội dung + báo trước/hạn, thời gian dự kiến, trạng thái, thao tác Sửa / Hủy / Xóa; thanh hàng
  loạt Xóa / Bỏ chọn; phân trang 14 dòng.
- Hộp thoại **Tạo / Sửa lịch nhắc** (`reminder_dialog.py`): A. hồ sơ liên quan, hạn xử lý, khoảng
  thời gian nhắc, ô thời điểm gửi dự kiến + giải thích; B. chọn mẫu thông báo (không có ô nội dung,
  không có xem trước — 02/12/2026); ô Bật nhắc nền sau khi lưu.
- Màn hình **Cấu hình nội dung thông báo** (`templates_page.py`, mở từ nút Cấu hình, không có mục
  riêng trên thanh điều hướng): danh sách mẫu + tìm kiếm; trình sửa (tên, nội dung, gạch đầu
  dòng, đường kẻ, emoji, chèn biến), đặt mặc định, xem trước Telegram/Windows Toast với dữ liệu
  minh họa; Xóa mẫu / Hủy thay đổi / Lưu mẫu; hỏi trước khi bỏ thay đổi chưa lưu.
- Quy tắc: [Nhắc nhở](reminders.md#nhắc-nhở--quy-tắc-nghiệp-vụ).

## Cài đặt (`presentation/settings.py`)

Ba khung **Dữ liệu (SQLite)**, **Telegram Bot**, **Sổ theo dõi Excel** xếp dọc trong một vùng cuộn; cột trái
cuộn tới khung tương ứng và tô mục đang xem. Nội dung từng mục trong [Cài đặt](settings.md). Hộp chọn file dùng Qt dialog trong ứng dụng.
