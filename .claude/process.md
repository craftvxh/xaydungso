# Xây Dựng Số — Tiến trình và bàn giao

**Cập nhật:** 02/12/2026 (giờ Việt Nam). **Git:** chỉ còn nhánh `main`; mọi module đã merge
(PR đến #9). Database schema **v8**. Phiên bản dự kiến phát hành: **0.2.0** (đã phát hành:
tag `v0.1.0`).

File này là nhật ký bàn giao, không thay thế đặc tả. Đặc tả, quyết định đã thay thế và trạng
thái kiểm chứng: [docs/README.md](docs/README.md). Quy tắc làm việc: [CLAUDE.md](CLAUDE.md).

## Đọc trước khi tiếp tục

1. `git status`, `git log --oneline -10` và code thực tế; không reset hoặc ghi đè thay đổi sẵn có.
2. Đọc [CLAUDE.md](CLAUDE.md), [docs/README.md](docs/README.md) và file đặc tả của module liên quan.
3. Chạy và kiểm thử bằng dữ liệu tạm (`XAYDUNGSO_DATA_DIR`, `APPDATA`, `LOCALAPPDATA` trỏ vào thư
   mục tạm). Mở app bằng code mới với dữ liệu thật sẽ tự nâng schema; bản cài cũ hơn khi đó
   không mở được database nữa.
4. Không ghi dữ liệu thử vào `docs/modules/excel/templates/so_theo_doi.xlsx`: đó là sổ làm việc
   mặc định của người dùng.

## Trạng thái module

| Module | Đặc tả | Trạng thái |
|---|---|---|
| Tổng quan, Quản lý hồ sơ | [dashboard.md](docs/dashboard.md), [records.md](docs/records.md) | Xong, chờ nghiệm thu thực tế |
| Nhắc nhở, mẫu thông báo, nhắc nền | [reminders.md](docs/reminders.md) | Xong; chưa kiểm chứng gửi thật với cấu hình chính |
| Sổ Excel | [excel.md](docs/excel.md) | Xong; chưa thử khóa file bằng Microsoft Excel thật |
| Cài đặt | [settings.md](docs/settings.md) | Xong, chờ nghiệm thu |
| Tính toán | [calculator.md](docs/calculator.md) | Xong code và test, chờ nghiệm thu |
| Trích xuất tọa độ, bản đồ DWG | [coordinates.md](docs/coordinates.md) | Xong code và test; chờ ảnh thật, DWG thật, máy sạch; ngưỡng cảnh báo chờ duyệt |
| Đóng gói | README, `packaging/` | Bộ cài 0.1.0 đã phát hành; bản mới chưa cài thử trên máy sạch |
| Văn bản Word | — | Hoãn |

## Lưu ý kỹ thuật chưa có trong đặc tả

- Nhắc nhở: kênh lỗi được thử lại với độ trễ 5…300 giây; kênh đã gửi không gửi lại.
- Windows Notification "đã gửi" chỉ nghĩa là API chấp nhận, không chứng minh popup đã hiện.
- Không bao giờ thoát Python khi `QThreadPool` còn tác vụ: tiến trình crash (0xC0000409). App
  chặn đóng khi bận; test GUI phải chờ hết tác vụ và `sip.delete` cửa sổ trước khi kết thúc.

## Việc tiếp theo

1. Người dùng nghiệm thu từng module với dữ liệu thật, ghi kết quả vào nhật ký dưới đây.
2. Trích xuất tọa độ: chấm bằng ảnh thật (`tools/ocr_benchmark.py`), đối chiếu một DWG thật,
   duyệt các ngưỡng cảnh báo.
3. Build bộ cài 0.2.0 và cài thử trên máy Windows sạch trước khi đổi link tải trên website.

## Nhật ký

| Ngày | Nội dung |
|---|---|
| 17/11/2026 | Foundation và các adapter ban đầu; 39 test nhưng UI chỉ có trang chào |
| 17/11/2026 | Tạo file bàn giao; ghi rõ thiếu chức năng thao tác được |
| 17/11/2026 | Người dùng cập nhật đặc tả: chốt dữ liệu, template, reminder hai kênh và hoãn Word |
| 17/11/2026 | Triển khai CRUD/UI/Excel/reminder runtime, mở desktop kiểm tra; 82 test đạt |
| 17/11/2026 | Thêm đặc tả Dashboard và triển khai trang mở mặc định qua Application/SQLite; 89 test đạt |
| 17/11/2026 | Cập nhật checklist Dashboard và bàn giao, đổi tên file tiến độ thành `process.md`, cập nhật liên kết; không thay đổi code |
| 17/11/2026 | Review trạng thái trên Windows: 83 test đạt, 5 lỗi do Application Control chặn DLL PyQt6, 1 bỏ qua; Ruff/format và hash template đạt; cập nhật bàn giao, không sửa code ứng dụng |
| 17/11/2026 | Người dùng tắt Smart App Control; kiểm tra lại Windows đạt 88 test, 1 bỏ qua; Ruff/format đạt; smoke khởi động Dashboard native và đóng sạch exit code 0; không sửa code ứng dụng |
| 17/11/2026 | Thêm launcher Windows `chay_xaydungso.bat` và hướng dẫn chạy; kiểm tra diff, chưa thử nhấp đúp launcher; không chạy lại pytest vì không sửa Python |
| 17/11/2026 | Sửa placeholder form hồ sơ: ví dụ từng trường, ngày/giờ gợi ý `dd/MM/yyyy HH:mm`, thời lượng số giây nguyên dương; giữ các trường theo dõi là văn bản nhập tay. Kiểm tra GUI workflow/foundation: 6 test đạt; Ruff/format đạt |
| 17/11/2026 | Thêm module Cài đặt Telegram và thư mục xuất Excel, token mã hóa DPAPI; worker đọc cấu hình đã lưu; 94 test đạt, 1 bỏ qua trên Windows |
| 17/11/2026 | Sửa workflow deadline trừ khoảng báo trước, schema v4 và lịch tự động cùng transaction; ghi workbook có sẵn A–O theo chế độ người dùng chọn, không ghi giờ nhắc; 110 test đạt, 1 bỏ qua; native Windows smoke đạt |
| 17/11/2026 | Tách CRUD và lịch nhắc, schema v5 giữ lịch cũ; chẩn đoán Telegram sai Chat ID/worker dừng/lịch chưa đến hạn; thêm kiểm tra kết nối và lỗi an toàn; 120 test đạt, 1 bỏ qua; đã gửi một tin test được API chấp nhận, giữ nguyên cấu hình; Chat ID chính do người dùng nhập trong Cài đặt |
| 17/11/2026 | Thêm Gửi tin thử Telegram, mặc định bật nhắc nền khi lưu lịch và nạp lại cấu hình Telegram trước mỗi lần gửi; 123 test đạt, 1 bỏ qua; không thay cấu hình chính bằng đích test |
| 17/11/2026 | Gộp còn một File Excel làm việc, dùng trực tiếp so_theo_doi.xlsx, luôn cập nhật theo mã; 124 test đạt, 1 bỏ qua; native UI và 9 test Settings sau chỉnh nhãn đạt |
| 17/11/2026 | Cố định toàn ứng dụng nền trắng/chữ đen, tắt Mica và dark mode; 125 test đạt, 1 bỏ qua; native Windows kiểm tra Dashboard/Cài đặt/form đạt |
| 18/11/2026 | Đổi BAT sang launcher WScript chạy ẩn, log/hộp thoại thay terminal; smoke end-to-end Windows từ working directory khác và đường dẫn có dấu cách/& đạt; không chạy lại pytest |
| 18/11/2026 | Xác nhận Excel tự ghi ngay khi Lưu hồ sơ, đổi nhãn thành Thử lại Excel và thông báo rõ hơn; kiểm tra GUI đọc ô đã ghi trước thao tác retry, 22 test liên quan đạt |
| 18/11/2026 | Tạo CONTEXT.md tổng hợp hiểu biết hiện tại, các quyết định đã thay thế, workflow hồ sơ/Excel/lịch nhắc/Telegram và giới hạn nghiệm thu; thêm link vào docs/README.md; kiểm tra UTF-8, liên kết và diff, không chạy lại test ứng dụng |
| 18/11/2026 | Parse thời gian form bắt buộc dd/mm/yyyy hh:mm có số 0 đầu. Theo yêu cầu người dùng bỏ cột STT: so_theo_doi.xlsx xóa cột A (dữ liệu và header dịch trái, A–N), writer/mapping/test/docs theo 14 cột; SQLite vốn không có STT nên không đổi schema; workbook cũ 15 cột bị từ chối; 125 test đạt, 1 bỏ qua; Ruff/format đạt; chưa mở thử trong Microsoft Excel |
| 18/11/2026 | Đổi cột G thành Ngày hẹn trả: header G3 so_theo_doi.xlsx, nhãn form, field `return_appointment_date`, migration schema v6 đổi tên cột SQLite giữ dữ liệu; thêm test migration v5→v6 |
| 18/11/2026 | Chuyển mockup HTML Quản lý hồ sơ sang PyQt/Fluent: thanh điều hướng Tổng quan / Quản lý hồ sơ / Nhắc nhở, Cài đặt ở đáy; trang hồ sơ có toolbar tìm + lọc trạng thái kèm số lượng, bảng mã/tên/địa chỉ/hạn/trạng thái (quá hạn đỏ), khung chi tiết 3 nhóm; bỏ các phần mockup chưa có dữ liệu (Loại công trình, Bản đồ quy hoạch, phân trang...). 129 test đạt, 1 bỏ qua; Ruff đạt; chỉ chụp offscreen, chưa xem native Windows |
| 18/11/2026 | Chỉnh giống thiết kế Stitch hơn: thanh tiêu đề/thanh điều hướng nền tím nhạt, logo, badge số hồ sơ chưa hoàn thành và lịch nhắc hôm nay; tiêu đề trang có ô icon; ô tìm có chip Ctrl+K; bộ lọc trạng thái có chấm/ô đếm; header bảng chữ hoa nền nhạt, mã hồ sơ font mono; chân bảng "Hiển thị N trên tổng số M"; khung chi tiết chữ nhỏ, nhãn (Còn 02 ngày). 129 test đạt, 1 bỏ qua; Ruff đạt; chụp offscreen |
| 18/11/2026 | Theo lựa chọn người dùng: ô tick + chọn tất cả, thao tác hàng loạt Hoàn thành/Chưa hoàn thành/Xóa (ghi Excel một lần, `Records.set_status`/`delete_many`), phân trang 14 dòng. 133 test đạt, 1 bỏ qua; Ruff đạt; chụp offscreen, chưa xem native |
| 18/11/2026 | Căn thẳng bảng hồ sơ (ô chọn tất cả, tiêu đề cột, badge). Làm lại hộp thoại Thêm/Sửa hồ sơ theo ảnh Stitch (`record_dialog.py`); Ngày hẹn trả kết quả kiểm tra định dạng dd/mm/yyyy hh:mm khi nhập mới/sửa. 133 test đạt, 1 bỏ qua; Ruff đạt; render native Windows |
| 18/11/2026 | Bảng hồ sơ thêm cột Số điện thoại, Ngày tiếp nhận, Ngày hẹn trả, Giao nhận (cuộn ngang, kéo được độ rộng); sửa chữ đè ở cột Trạng thái; khung chi tiết chỉ hiện khi chọn hồ sơ. 133 test đạt, 1 bỏ qua; Ruff đạt; render native Windows |
| 18/11/2026 | Theo yêu cầu: cột thời gian liền nhau, Trạng thái ở cuối; thêm đường kẻ cột; bảng giãn hết chiều ngang khi đóng khung chi tiết. 133 test đạt, 1 bỏ qua; Ruff đạt; render native Windows |
| 18/11/2026 | Bỏ chip và phím tắt Ctrl+K ở ô tìm kiếm hồ sơ |
| 18/11/2026 | Làm lại trang Tổng quan theo ảnh Stitch: thẻ Quá hạn thay Nhắc hôm nay (badge vẫn giữ), % tổng số, bảng Hồ sơ cần chú ý (quá hạn hoặc hạn trong 24 giờ, tối đa 10, nút Chi tiết nhảy tới hồ sơ), thẻ lịch nhắc sắp tới, nút Thêm hồ sơ. Snapshot thêm `open_deadlines`/`overdue_records`/`attention`. Test backend + UI mới |
| 18/11/2026 | Tổng quan: bỏ % tổng số, Đã hoàn thành màu xanh lá. Trang Nhắc nhở làm lại theo zip Stitch (`reminders_page.py`): thẻ Chờ gửi/Đã gửi/Gửi lỗi, tìm/lọc/sắp xếp, bảng theo kênh, thao tác Sửa/Hủy, phân trang; Cấu hình mở Cài đặt. Form tạo/sửa lịch giữ nguyên |
| 18/11/2026 | Hộp thoại Tạo/Sửa lịch nhắc theo ảnh Stitch (`reminder_dialog.py`); tách khung hộp thoại dùng chung `card_dialog.py` cho cả form hồ sơ; bỏ EditorDialog/ReminderDialog cũ trong `forms.py`; DurationInput thành danh sách "Trước …" + tự nhập giây |
| 18/11/2026 | Trang Nhắc nhở: thêm cột ô tick + chọn tất cả, thanh thao tác Xóa/Bỏ chọn và nút xóa từng lịch; `SqliteReminders.delete` xóa vĩnh viễn (cascade lịch sử gửi), giữ lịch đang gửi. Test store + GUI |
| 18/11/2026 | Ô tick nhỏ 16px theo DESIGN.md (bảng, tiêu đề, hộp thoại); bấm ô tick không chọn dòng; thêm hiệu ứng mở khung chi tiết, thanh thao tác hàng loạt và hiện hộp thoại (`motion.py`) |
| 19/11/2026 | Bỏ dòng logo "Xây Dựng Số" trong thanh điều hướng theo yêu cầu (tên vẫn ở thanh tiêu đề) |
| 19/11/2026 | Chuyển 21 icon sang Fluent UI System Icons (Windows 11, MIT) — người dùng đồng ý tải SVG từ github.com/microsoft/fluentui-system-icons; `icons.py` + thư mục `icons/` kèm LICENSE, thêm vào build PyInstaller; test icon. Bản .exe chưa build lại để kiểm tra |
| 19/11/2026 | Màn hình Nhắc nhở → Cấu hình theo zip Stitch: quản lý mẫu nội dung thông báo (SQLite v7 `notification_templates`, 4 mẫu sẵn, một mặc định), biến {{ma_ho_so}}/{{ho_ten}}/{{han_xu_ly}}, văn bản thường nhiều dòng theo lựa chọn người dùng, xem trước Telegram/Windows; form lịch nhắc dùng mẫu đã lưu, ô nội dung nhiều dòng. Test domain/SQLite/GUI |
| 19/11/2026 | Hộp xác nhận (xóa/hủy lịch/bỏ thay đổi) chỉ hiện thẻ, nền làm mờ nhẹ slate ~30% thay vì phủ trắng; nút nguy hiểm màu đỏ (`ConfirmBox`) |
| 19/11/2026 | Làm lại trang Cài đặt theo ảnh: 3 mục Dữ liệu (SQLite) / Telegram Bot / Sổ theo dõi Excel, thẻ thông số chỉ đọc (`SqliteDiagnostics`), kiểm tra Telegram trả thêm tên cuộc trò chuyện; bỏ Sao lưu/Nhập Excel (cấm), Nhật ký xử lý/Tự phát hiện ID (chưa đặc tả). Test diagnostics + GUI |
| 19/11/2026 | Cập nhật toàn bộ `docs/` và README theo hành vi hiện tại; gộp và xóa 6 file trùng lặp (architecture/layers, roadmap/phase-01, development/implementation-status, cpxd/workflow, excel/export-workflow, reminders/overview); kiểm tra không còn link hỏng. 158 test đạt, 1 bỏ qua |
| 19/11/2026 | Tổng quan: trạng thái trống căn giữa (icon + tiêu đề + mô tả); thẻ Chưa hoàn thành vàng, Đã hoàn thành xanh lá, Quá hạn đỏ. Chuẩn hóa chữ: font và thang cỡ gom về `theme.py` (token `@font`/`@mono`/`@fs_*`), từ 14 cỡ còn 7; Consolas cho mã hồ sơ và ngày giờ trong bảng; sửa ô Mã hồ sơ trong form không ăn Consolas. Đo lại font thực tế mọi trang/hộp thoại + render native. 159 test đạt, 1 lỗi do workbook làm việc mất dòng 5 trống (không liên quan), 1 bỏ qua |
| 19/11/2026 | Đổi logo ứng dụng sang `presentation/logo.svg` (navy) cho cửa sổ/thanh tác vụ (AppUserModelID riêng), tạo `packaging/xaydungso.ico` 9 cỡ bằng `packaging/make_icon.py` cho bản `.exe`. Gộp `docs/` từ 16 file thành 8 file phẳng (README kèm lộ trình, architecture, ui, dashboard, records, excel, reminders, settings); giữ nguyên đường dẫn mẫu `so_theo_doi.xlsx`; cập nhật AGENTS/README/CONTEXT, kiểm tra không còn link/anchor hỏng |
| 19/11/2026 | Theo yêu cầu: chuyển 8 file đặc tả từ `docs/` sang `.claude/docs/`; thay `AGENTS.md` bằng `CLAUDE.md` (Claude Code tự nạp), viết gọn lại và cập nhật bảng định tuyến tài liệu. `docs/` chỉ còn `modules/excel/templates/so_theo_doi.xlsx` vì app, cấu hình người dùng và build đang dùng đường dẫn này. Kiểm tra link/anchor: không lỗi |
| 19/11/2026 | Chuyển `CLAUDE.md` và `process.md` vào `.claude/` (Claude Code vẫn tự nạp `.claude/CLAUDE.md`); gộp phần riêng của `CONTEXT.md` (quyết định đã thay thế, kiểm chứng/chưa nghiệm thu) vào `.claude/docs/README.md` rồi xóa `CONTEXT.md`. Gốc dự án chỉ còn `README.md`. Các mục nhật ký cũ có thể nhắc đường dẫn cũ |
| 19/11/2026 | Trang tải xuống tĩnh `website/` theo zip Stitch (Miasma, CSS thuần thay Tailwind CDN, icon Lucide nội tuyến); nút tải trỏ `releases/latest/download/<RELEASE_ASSET>` cấu hình trong `website/js/config.js` (tạm `XayDungSo.exe` — chưa có bản phát hành; bản onedir hiện tại không chạy được nếu chỉ tải một .exe). Sửa nội dung không đúng sự thật của bản Stitch (số phiên bản, dung lượng, phím tắt, Google Drive). Thêm `.github/workflows/deploy-website.yml` (Pages, chỉ đăng `website/`). Kiểm tra render 1280px/375px, link nội bộ; chưa chạy workflow trên GitHub |
| 19/11/2026 | Logo: hiện trên thanh tiêu đề (trước tên app); thanh tác vụ hiện logo nhờ AppUserModelID gán cho từng cửa sổ (`presentation/taskbar.py`, Python bản Store bỏ qua ID tiến trình); thêm nền trắng dưới phần rỗng của logo để rõ trên thanh tác vụ tối, tạo lại `.ico`. Đã chụp thanh tác vụ thật xác nhận. Test `tests/test_taskbar.py` |
| 19/11/2026 | Chỉ hỗ trợ Windows: bỏ nhánh Linux (thư mục XDG, khóa `fcntl`, `start_new_session`), bỏ các kiểm tra `sys.platform` trong DPAPI, toast, taskbar, build; bỏ `skipif` theo nền tảng và test giả lập Linux. Giữ marker `sys_platform == 'win32'` trong pyproject để không phải khóa lại `uv.lock`. 160 test đạt, 1 lỗi Excel cũ, 1 bỏ qua (symlink cần Developer Mode) |
| 19/11/2026 | Excel: người dùng chốt chỉ cần đúng tiêu đề/tên trường; định dạng dòng dữ liệu của file trống không quan trọng. Bỏ hai kiểm tra chiều cao/style dòng 6 trong `test_snapshot_preserves_template_parts_layout_and_text` (phụ thuộc dòng 5 mẫu của file làm việc); không đổi code ghi Excel, không sửa workbook. 161 test đạt, 1 bỏ qua |
| 19/11/2026 | Khởi động cùng Windows (người dùng chọn: chỉ nhắc nền, tự bật lần đầu mở app): `infrastructure/startup.py` tạo lối tắt `Xây Dựng Số - Nhắc nền.lnk` trong Startup qua PowerShell/WScript.Shell (giá trị base64, lưu tên ASCII rồi đổi tên); `worker_command()` dùng chung; công tắc ở Cài đặt → Telegram Bot. Đã thử thật: lối tắt tạo trong Startup, mở lối tắt chạy được worker ẩn (thư mục tạm). Phát hiện: Python Store chuyển hướng thư mục dữ liệu sang `Packages\...\LocalCache\Local\xaydungso`. 165 test đạt, 1 bỏ qua |
| 19/11/2026 | Sửa build: `--specpath build` làm đường dẫn `--add-data` tương đối bị tìm trong `build/`; đổi sang đường dẫn tuyệt đối (dấu `;`). Đã build `dist/XayDungSo` (97 MB) và chạy thật với thư mục dữ liệu/APPDATA tạm: cửa sổ mở, tạo database, tạo lối tắt Startup trỏ `XayDungSo.exe --reminder-worker`, mở lối tắt chạy được worker ẩn, `--reminder-worker --once` thoát 0 |
| 19/11/2026 | Khay hệ thống (người dùng chọn cách 2: icon khi app mở, nhấp đúp mở app): X ẩn xuống khay, menu Mở/Thoát (`presentation/tray.py`); một GUI mỗi người dùng qua `QLocalServer` (`presentation/single_instance.py`); VBS dùng `launcher-2.log` khi `launcher.log` bị giữ (trước đó lần mở thứ hai qua VBS báo lỗi). Đã thử thật qua VBS: ẩn, mở lần 2 hiện lại cửa sổ cũ; Thoát kết thúc mã 0. Test `tests/test_tray.py` |
| 19/11/2026 | Sửa lỗi launcher báo `-1073741819` (0xC0000005 trong Qt6Widgets) sau khi Thoát từ khay: app thoát mã 0 nhưng cửa sổ (tray/server giữ tham chiếu) bị hủy lúc tắt Python, sau QApplication. Nay `app.py` đóng server và `sip.delete(window)` trước khi trả về. Event log xác nhận lỗi cũ; 3 lần thoát qua menu khay sau khi sửa không còn crash |
| 19/11/2026 | Menu khay chỉ chữ: **Mở**, **Thoát**. Cửa sổ mở giữa màn hình (`MainWindow.center_on_screen`, màn hình có chuột, vùng làm việc); đo thật 1280×800 tại (320,120) trên màn hình 1920×1032 |
| 19/11/2026 | Bỏ thông báo "Xây Dựng Số vẫn đang chạy" khi bấm X ẩn xuống khay (người dùng yêu cầu) |
| 19/11/2026 | Bộ cài `dist/xaydungso_setup.exe` (28 MB) từ `packaging/xaydungso.iss` bằng Inno Setup 7.1.1: cài theo người dùng, lối tắt Start Menu, tự tắt bản đang chạy (`PrepareToInstall` + taskkill, vì X chỉ ẩn xuống khay), gỡ cài đặt xóa lối tắt Startup và giữ dữ liệu. Đã thử thật: cài im lặng vào thư mục tạm, mở app, gỡ cài đặt (tắt app, xóa file/lối tắt/mục Apps), không crash. Chưa thử cài bằng giao diện và đăng nhập lại Windows với bản cài |
| 27/11/2026 | Văn bản GPXD (người dùng chọn: trang riêng, chỉ nhập rồi xuất, hộp Lưu thành, ngày cấp "ngày dd tháng mm năm yyyy", số thập phân dấu phẩy): mẫu `docs/modules/word/GPXD.docx` (32 biến Jinja) render bằng `docxtpl` (thêm dependency); `domain/gpxd.py`, `application/gpxd.py`, `infrastructure/word.py` (file tạm + replace, báo lỗi khi file đang mở), `presentation/gpxd_page.py`, mẫu đóng gói vào `templates/`. Đặc tả `.claude/docs/word.md` (trường bắt buộc tối thiểu và vài định dạng là TBD). 176 test đạt, 1 bỏ qua; Ruff đạt; render trang native. Chưa mở file kết quả bằng Microsoft Word thật, chưa build lại `.exe` |
| 27/11/2026 | Kiểm tra bằng Microsoft Word 16 thật: file GPXD tạo ra (đủ trường và tối thiểu) mở không lỗi, 2 trang, giữ định dạng mẫu. Theo yêu cầu: "Dự kiến thời gian hoàn thành" cố định 12 tháng trong `GPXD.docx` (thay biến `thoi_gian_hoan_thanh` bằng chữ), bỏ ô nhập trong app |
| 27/11/2026 | Theo yêu cầu: bỏ 4 ô ghi chú (thửa đất, mật độ, hệ số, chiều cao); mỗi dòng còn một ô gõ cả đơn vị và ghi chú, in đúng như gõ. Trong `GPXD.docx` bỏ các khối `{% if *_ghi_chu %}` và chữ `%`/`lần`/`m` cố định ở ba dòng này |
| 30/11/2026 | Theo yêu cầu: loại bỏ chức năng tạo GPXD — gỡ trang, service, renderer, test, `word.md`, dependency `docxtpl` và mục build (các dòng 27/11 ở trên chỉ còn là lịch sử). Sau đó xóa luôn file mẫu `docs/modules/word/GPXD.docx` theo yêu cầu (chuyển vào Thùng rác Windows) |
| 01/12/2026 | Trích xuất tọa độ, CE-00: phân tích repo/môi trường, cập nhật plan thêm CE-02 quản lý bản đồ DWG (`.claude/docs/coordinates.md`). Chưa có code, chưa thêm dependency. AutoCAD 2024 có đăng ký COM, chưa chạy thử; OCR runtime mới resolve, chưa cài. 167 test đạt, 1 bỏ qua; Ruff đạt |
| 01/12/2026 | CE-01: `AutoCADService` (COM), `CoordinatePoint`/`to_cad`, cổng `CadService`; khai báo trực tiếp `pywin32`. 197 test đạt, 2 bỏ qua (symlink; test AutoCAD thật cần bật); Ruff đạt. Test thật AutoCAD 2024 trên DWG tạm đạt. Chưa đối chiếu DWG thật, chưa nối UI, chưa build `.exe` |
| 01/12/2026 | CE-02: quản lý bản đồ DWG — migration 8 (`ban_do`), `SqliteMaps`, `MapService`, trang Trích xuất tọa độ với tab Quản lý bản đồ, hàng đợi riêng. 230 test đạt, 2 bỏ qua; Ruff đạt; render native và mở AutoCAD thật bằng dữ liệu tạm. Chưa nghiệm thu với dữ liệu thật, chưa build `.exe`. Test có sẵn `test_tray::test_close_hides_to_tray_and_quit_exits` thỉnh thoảng crash lúc thoát (0xC0000409): HEAD 1/90 lần, bản mới 2/90 — chưa sửa |
| 01/12/2026 | CE-03: tiền xử lý ảnh (`ImagePreprocessor`), đọc clipboard; thêm `numpy`, `opencv-python-headless` 4.x. 329 test đạt, 2 bỏ qua; Ruff đạt. Chỉ đo trên ảnh tự sinh, chưa có ảnh thật, chưa nối UI, chưa build `.exe` |
| 01/12/2026 | Sửa test tray chập chờn: test thoát khi còn tác vụ nền (ép bận: crash 141/300; chờ xong: 0/600). Kèm lỗi thật: `TemplatesPage` thiếu `feedback` nên app sập khi đóng lúc bận; thêm test cho mọi trang. Test `updated_at` chập chờn do đồng hồ Windows cũng đã sửa |
| 01/12/2026 | CE-04 → CE-08: OCR (RapidOCR/PP-OCRv6), đọc bảng, parse, tab Trích xuất, nối AutoCAD, `tools/ocr_benchmark.py`, đóng gói thử ở `dist/ce`. 454 test đạt, 2 bỏ qua; Ruff đạt. Số liệu và phần chưa kiểm chứng: `docs/coordinates.md` |
| 01/12/2026 | Tính toán (người dùng duyệt, nguồn sheet `tinhtoan` do người dùng xác nhận): `domain/calculator.py`, `calculator_form.py`, trang `calculator_page.py`, mục điều hướng; không đổi schema, không lưu. 517 test đạt, 2 bỏ qua; Ruff đạt; render native bằng dữ liệu tạm, ca nghiệm thu đúng 8 kết quả. Chưa đối chiếu Bảng 2.8 với văn bản QCVN, chưa nghiệm thu, chưa build `.exe`. Quy tắc chưa chốt: `docs/calculator.md` |
| 01/12/2026 | Thử theme Architect Sand (bảng màu người dùng gửi): đổi `COLORS`, thêm token `sidebar`/`accent`, thay màu lạnh ghi cứng; sửa nền trang Hồ sơ không được tô. Render native mọi trang bằng dữ liệu tạm. Màu trạng thái và logo giữ nguyên. Chờ người dùng chốt |
| 02/12/2026 | Design System v2.0 theo đặc tả người dùng duyệt: token tập trung, `components.py`, `SolidNavItem`, nút/ô nhập/bảng/chip dùng chung cho mọi trang và hộp thoại; không đổi domain, application, infrastructure, schema. Test mới `test_components.py`. 526 test đạt, 2 bỏ qua; Ruff đạt. Render native bằng dữ liệu tạm ở 1280×800, 1920×1080 và `QT_SCALE_FACTOR` 1.25/1.5. Chưa thử DPI thật của Windows, chưa build `.exe`, chưa nghiệm thu |
| 02/12/2026 | Cài đặt: rút gọn nhãn, ghi chú và thông báo theo yêu cầu; giải thích còn cần chuyển sang tooltip. Không đổi hành vi |
| 02/12/2026 | Icon sidebar: `calculator` (Tính toán) và `scan_text` (Trích xuất tọa độ), người dùng đồng ý tải từ github.com/microsoft/fluentui-system-icons (MIT) |
| 02/12/2026 | Dọn repo: xóa các nhánh đã merge, chỉ còn `main`. Cập nhật `CLAUDE.md` (phạm vi, bảng tài liệu, hạn chế hiện tại) và trạng thái trong `README.md`; rút gọn phần đầu file này (bỏ thông tin Linux, HEAD, số liệu cũ; giữ nhật ký). Nâng version lên 0.2.0 trong `pyproject.toml`, `uv.lock`, `xaydungso.iss`; website vẫn ghi 0.1.0 tới khi phát hành bộ cài mới |

Cập nhật file này sau mỗi phiên, phân biệt code đã có, kiểm tra đã chạy và phần chưa nghiệm thu.
