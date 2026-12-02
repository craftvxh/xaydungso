# Xây Dựng Số (`xaydungso`)

Ứng dụng desktop Windows giúp một người quản lý hồ sơ cấp phép xây dựng, theo dõi hạn xử lý, nhắc việc
qua Telegram / Windows, ghi sổ theo dõi Excel, tính chỉ tiêu xây dựng và trích xuất tọa độ sang AutoCAD.
Chạy cục bộ, không cần máy chủ hay đăng nhập.

> **Trạng thái (0.2.0):** Đã có Tổng quan, Quản lý hồ sơ, Nhắc nhở (kèm mẫu thông báo), ghi sổ Excel,
> Trích xuất tọa độ, Tính toán, Cài đặt và nút **Hướng dẫn** (PDF) ở mỗi tab. Kiểm thử tự động đạt trên
> Windows. Chưa nghiệm thu: gửi Telegram/popup Windows thật với cấu hình chính, khóa file bằng Microsoft
> Excel thật, trích xuất tọa độ với ảnh và bản đồ DWG thật, bộ cài 0.2.0 trên máy Windows sạch.
> Tạo văn bản Word đang hoãn.

## Chức năng

- **Tổng quan** (mở mặc định): thẻ Tổng hồ sơ, Chưa hoàn thành, Đã hoàn thành, Sắp đến hạn (kèm số quá
  hạn); bảng hồ sơ quá hạn hoặc đến hạn trong 24 giờ; lịch nhắc sắp tới.
- **Quản lý hồ sơ**: thêm/sửa/xóa vĩnh viễn, tìm kiếm, lọc trạng thái, phân trang, thao tác hàng
  loạt (đổi trạng thái, xóa), khung chi tiết. Mã hồ sơ và họ tên là bắt buộc.
- **Sổ Excel**: sau mỗi thay đổi, tự ghi vào file `.xlsx` có sẵn theo mẫu 14 cột A–N (mặc định
  `templates/so_theo_doi.xlsx`); giữ dòng cũ, thêm/sửa theo mã hồ sơ. Không đọc ngược từ Excel.
- **Nhắc nhở**: lịch riêng theo *hạn xử lý − khoảng báo trước* (chọn sẵn từ 30 phút tới 1 tuần, hoặc tự nhập số giây), gửi trong
  07:00–23:00 qua Telegram và Windows Notification (trạng thái/thử lại từng kênh); nhắc nền chạy cả khi
  đóng cửa sổ. Nội dung lấy từ mẫu: **Cấu hình** quản lý mẫu có biến `{{ma_ho_so}}`, `{{ho_ten}}`,
  `{{han_xu_ly}}`.
- **Trích xuất tọa độ**: đọc bảng tọa độ từ ảnh (offline), đối chiếu và sửa, sao chép lệnh PL, mở bản đồ
  DWG trong AutoCAD, vẽ đường bao và phóng tới thửa; không tự lưu bản vẽ. Quản lý danh sách bản đồ DWG
  ([hướng dẫn](.claude/docs/coordinates.md#hướng-dẫn-sử-dụng)).
- **Tính toán**: mật độ xây dựng, hệ số sử dụng đất, tổng diện tích sàn, chiều cao công trình cho nhà ở
  riêng lẻ; tính lại ngay khi nhập, sao chép kết quả, không lưu ([quy tắc](.claude/docs/calculator.md)).
- **Cài đặt**: thông tin cơ sở dữ liệu (chỉ đọc); Telegram — Bot Token (mã hóa theo tài khoản Windows),
  Chat ID (nút **Lấy Chat ID** tự điền sau khi nhắn /start cho bot), Kiểm tra, Gửi thử; chọn file Excel
  làm việc; công tắc **Nhắc nền cùng Windows** và **Chạy nền khi đóng cửa sổ**.
- **Hướng dẫn**: nút ở góc trên bên phải mỗi tab mở PDF hướng dẫn ngay trong app (phóng to, thu nhỏ,
  cuộn). Các file nằm trong `guides/` và được đóng gói kèm bộ cài.

## Chạy trên Windows

Nhấp đúp `chay_xaydungso.vbs` (hoặc `chay_xaydungso.bat`) trong thư mục dự án. Cần cài
[uv](https://docs.astral.sh/uv/); launcher dùng `uv.lock` và chạy ẩn, lỗi báo bằng hộp thoại, log
lần chạy gần nhất ở `%LOCALAPPDATA%\xaydungso\launcher.log`. Giữ hai file launcher cùng thư mục.

Nút đóng (X): mặc định ẩn phần mềm xuống khay hệ thống (nhấp đúp icon ở khay để mở lại, chuột phải →
**Thoát** để tắt hẳn); tắt **Cài đặt → Ứng dụng → Chạy nền khi đóng cửa sổ** thì X thoát hẳn. Nhắc nền là
tiến trình riêng, vẫn chạy khi app đã thoát. Mở phần mềm lần nữa khi đang chạy sẽ hiện lại cửa sổ cũ,
không mở thêm bản mới.

Sau khi cập nhật code: đóng và mở lại phần mềm; nếu nhắc nền đang chạy, dừng rồi bật lại.

## Dữ liệu

- Thư mục dữ liệu: `%LOCALAPPDATA%\xaydungso`; đặt `XAYDUNGSO_DATA_DIR` để dùng thư mục khác.
  Ứng dụng chỉ hỗ trợ Windows (10/11).
- Gồm `xaydungso.sqlite3` (nguồn dữ liệu chính), `settings.json`, `reminders.log`, `launcher.log`.
- Database tự nâng cấp schema khi mở (hiện v8; bản cài cũ hơn sẽ từ chối mở), không xóa dữ liệu cũ.
  Không có sao lưu/khôi phục trong ứng dụng, không nhập dữ liệu từ Excel.

## Phát triển

Python 3.12 · PyQt6 · PyQt6-Fluent-Widgets · SQLite · pypdfium2 (xem PDF hướng dẫn) · uv · pytest · Ruff.
Kiến trúc Modular Monolith phân lớp ([Kiến trúc](.claude/docs/architecture.md)).

```powershell
uv sync --locked
uv run xaydungso                 # hoặc: uv run python -m xaydungso
uv run xaydungso-reminders       # nhắc nền không cần GUI (--once, --data-dir)
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

Đóng gói Windows (dừng nhắc nền và Thoát app trước):

1. `uv run python packaging/build_windows.py` → `dist\XayDungSo\XayDungSo.exe` (PyInstaller, kèm
   `templates/`, `guides/`, icon, OCR và PDFium).
2. Biên dịch bộ cài bằng Inno Setup 7 → `dist\xaydungso_setup.exe`:
   `& "$env:LOCALAPPDATA\Programs\Inno Setup 7\ISCC.exe" packaging\xaydungso.iss`

Bộ cài cài cho riêng người dùng (không cần admin) vào `%LOCALAPPDATA%\Programs\XayDungSo`, tạo lối
tắt Start Menu (Desktop tùy chọn), tự tắt bản đang chạy trước khi cài đè; gỡ cài đặt xóa lối tắt
Startup nhưng giữ dữ liệu `%LOCALAPPDATA%\xaydungso`. Chưa ký số (dùng nội bộ). Mỗi bản mới: tăng
`version` trong `pyproject.toml` và `AppVersion` trong `packaging/xaydungso.iss`, giữ nguyên `AppId`.

Nhắc nền tự chạy ẩn khi đăng nhập Windows (lối tắt trong Startup, tạo ở lần mở app đầu tiên; tắt ở
Cài đặt → Telegram → **Nhắc nền cùng Windows** hoặc Task Manager → Startup apps).

## Tài liệu

- [Mục lục tài liệu](.claude/docs/README.md) — đặc tả từng module, giao diện, kiến trúc, kiểm thử
- [Vận hành nhắc nhở và khắc phục Telegram](.claude/docs/reminders.md#nhắc-nhở--vận-hành-và-khắc-phục-sự-cố)
- [Lộ trình](.claude/docs/README.md#lộ-trình) · [Nhật ký bàn giao](.claude/process.md) 
- Hướng dẫn sử dụng cho người dùng: các file PDF trong [`guides/`](guides/)

