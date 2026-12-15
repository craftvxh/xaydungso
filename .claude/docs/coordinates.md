# Trích xuất tọa độ — phân tích và kế hoạch

Nguồn: implementation plan và yêu cầu bổ sung "DWG Map Management" của người dùng (01/12/2026).
Mã phase dùng tiền tố `CE-` để không lẫn với lộ trình chung. Mỗi phase là một lượt làm việc riêng,
có code, test, báo cáo; chỉ sang phase sau khi không còn blocker nghiêm trọng.

## Phạm vi và ràng buộc

`Ảnh → tiền xử lý → tìm bảng → OCR → parse → kiểm tra → xác nhận → chọn bản đồ → AutoCAD: vẽ Polyline kín, zoom`

- Offline, CPU; không LLM, AI cloud, Docker. OCR và COM không chạy trên UI thread.
- Không suy đoán, tự sửa, làm tròn chữ số; không đổi thứ tự đỉnh. Giữ raw text, bounding box.
- Không gọi `Save`/`SaveAs`; không sao chép, xóa, chỉnh sửa file DWG trên đĩa.
- Không lưu ảnh/lịch sử trích xuất vào database; không ghi ảnh, tọa độ, đường dẫn bản đồ vào log.
- Không phải hệ thống GIS. `ban_do` nằm trong `xaydungso.sqlite3` hiện có, không có database riêng.

## CE-00 — Kết quả phân tích

### Kiến trúc hiện tại

- Layer và quy tắc phụ thuộc: [architecture.md](architecture.md). Composition root `app.py`.
- Navigation: `MainWindow.addSubInterface`; chưa có trang nào dùng Pivot/SegmentedWidget.
- Nền: `TaskRunner` bọc `QThreadPool` một luồng, dùng chung mọi trang; `closeEvent` chặn đóng khi bận.
- Migration: tuple `MIGRATIONS` chỉ tiến, hiện v7. Mẫu "tối đa một mặc định" đã có
  (`one_default_template`, unique partial index).
- Cài đặt: `settings.json` version 2, ghi lại toàn bộ khóa khi lưu. Module này **không cần sửa Settings**:
  bản đồ và mặc định nằm trong SQLite (thay cho "lưu đường dẫn DWG gần nhất" của plan đầu).
- Đóng gói: PyInstaller onedir; Inno Setup lấy đệ quy toàn thư mục nên dự kiến không phải sửa `.iss`.
- `AGENTS.md` không còn tồn tại; nội dung đã chuyển vào `.claude/CLAUDE.md`.

### Môi trường đã kiểm tra

| Mục | Kết quả |
|---|---|
| Python | 3.12.10 x64 |
| AutoCAD | 2024 (R24.3, 24.3.61.0); `acad.exe` có trên đĩa |
| COM | ProgID `AutoCAD.Application` (không kèm phiên bản) và `.24`, `.24.1`–`.24.3` đều trỏ AutoCAD 2024 |
| pywin32 | 312, đã có trong `uv.lock` (gián tiếp qua pyqt6-frameless-window); import `win32com`, `pythoncom` được |
| Test trước khi làm | 167 passed, 1 skipped; Ruff check/format đạt |
| Kích thước hiện tại | `dist/XayDungSo` 98 MB, bộ cài 29 MB |

Chưa khởi động AutoCAD qua COM (việc của CE-01). Chưa cài hay chạy OCR runtime nào: bảng dưới chỉ là kết
quả resolve của uv cho cp312/win_amd64 và dung lượng wheel trên PyPI.

### OCR runtime

| | PaddleOCR 3.7 + PaddlePaddle 3.3 | RapidOCR 3.10 + ONNX Runtime 1.32 |
|---|---|---|
| Resolve cp312 Windows | Được | Được |
| Số gói (kể cả gián tiếp) | 72 | 21 |
| Wheel runtime chính | paddlepaddle 104,8 MB | onnxruntime 16,7 MB + rapidocr 27,3 MB |
| Gói mạng kéo theo | aistudio-sdk, bce-python-sdk, huggingface-hub, modelscope, aiohttp… | requests |

Plan chỉ định PaddleOCR nên đó là mặc định của CE-04. RapidOCR là phương án cùng họ model PP-OCR dạng ONNX,
ít phụ thuộc hơn. **TBD:** chốt runtime ở đầu CE-04 sau khi thử cả hai bằng ảnh thật.

### Dependencies

| Gói | Phase | Ghi chú |
|---|---|---|
| `pywin32` | CE-01 | Khai báo trực tiếp vì code import trực tiếp |
| OpenCV, `numpy` | CE-03 | Chỉ một biến thể OpenCV, tương thích OCR runtime (PaddleOCR resolve về `opencv-contrib-python` 4.10.0.84) |
| OCR runtime + model local | CE-04 | TBD như trên |

Không thêm thư viện hình học trực tiếp: kiểm tra đa giác viết bằng `Decimal`.

### Files cần tạo / sửa

| Phase | Tạo | Sửa |
|---|---|---|
| CE-01 | `domain/coordinates.py` (`CoordinatePoint`), `infrastructure/autocad.py`, `tests/test_autocad.py` | `application/ports.py`, `pyproject.toml`, `uv.lock` |
| CE-02 | `domain/maps.py`, `application/maps.py`, `infrastructure/maps.py`, `presentation/{coordinates_page,maps_tab,map_dialog}.py`, `tests/test_maps.py`, `tests/test_maps_ui.py` | `database.py` (migration 8), `app.py`, `main_window.py`, `test_records.py` (schema 7→8), icon |
| CE-03 | `infrastructure/image_preprocessing.py`, test | `pyproject.toml`, `uv.lock` |
| CE-04 | `infrastructure/ocr.py`, model local, test, script benchmark | `core/paths.py`, `pyproject.toml`, `uv.lock` |
| CE-05 | `domain/coordinate_parser.py`, test | `domain/coordinates.py` |
| CE-06 | `presentation/{image_view,coordinate_table}.py`, test | `coordinates_page.py`, `ui.md` |
| CE-07 | `application/coordinate_extraction.py`, test | `app.py`, `coordinates_page.py` |
| CE-08 | Bộ ảnh ground truth, benchmark | `packaging/build_windows.py`, README, tài liệu |

### Rủi ro kỹ thuật và cách xử lý

1. **COM apartment:** luồng `QThreadPool` có thể bị thay. Mỗi job tự `CoInitialize`/`CoUninitialize`, không
   giữ COM object giữa các job.
2. **AutoCAD bận** (`RPC_E_CALL_REJECTED`, `RPC_E_SERVERCALL_RETRYLATER`): thử lại có giới hạn thời gian rồi
   báo lỗi. Không thử lại lời gọi vẽ khi không chắc nó đã chạy hay chưa (tránh hai Polyline). Một lời gọi COM
   đang treo không hủy được.
3. **Một luồng dùng chung:** OCR/COM lâu sẽ chặn lưu hồ sơ. Module dùng `TaskRunner` riêng; `closeEvent` phải
   kiểm tra cả hai. `closeEvent` gọi `currentWidget().feedback` nên trang mới phải có `feedback`.
4. **Quyền admin:** AutoCAD chạy elevated thì app thường không thấy qua Running Object Table.
5. **Quyền ghi:** bản đồ mở có quyền ghi (hoặc tái sử dụng bản đang mở) nên Polyline nằm trong bản vẽ ghi được;
   app không lưu nhưng người dùng có thể bấm Ctrl+S hoặc "Yes" khi đóng. AutoCAD tạo `.dwl`/`.dwl2` cạnh file;
   file có thuộc tính Read-only hoặc đang bị người khác mở thì AutoCAD vẫn mở chỉ đọc (`CadDocument.read_only`).
6. **Hệ tọa độ:** vẽ bằng `AddLightWeightPolyline` trong Model Space, tránh UCS/OSNAP của `_PLINE`. Không thể
   suy ra múi/kinh tuyến trục VN-2000 từ con số. Đọc `INSUNITS`, `EXTMIN/EXTMAX` để cảnh báo, không tự đổi đơn
   vị hay tịnh tiến. DWG thật phải được đối chiếu thủ công.
7. **Độ chính xác:** COM nhận double; chỉ đổi `Decimal → float` ở biên `AutoCADService`.
8. **Xung đột DLL:** PyQt6 mang theo `MSVCP140.dll`; phải thử import PyQt6 trước OCR runtime, cả bản frozen.
   Nếu lỗi, cân nhắc chạy OCR trong tiến trình con.
9. **Worker nhắc nền** dùng chung `.exe`: import OCR/COM phải lazy để worker không nạp.
10. **Mạng:** OCR nhận đường dẫn model tường minh; test khi chặn mạng để chắc không tự tải.
11. **Trùng đường dẫn Unicode:** `COLLATE NOCASE` của SQLite chỉ xử lý ASCII, không đủ cho tên tiếng Việt
    (xem CE-02).

## CE-01 — AutoCAD Integration

`AutoCADService` (`connect`, `open_document`, `draw_polygon`, `zoom_to_coordinates`) bằng COM qua ProgID
không phiên bản. Mở DWG và vẽ là hai thao tác tách rời (CE-02 mở mà không vẽ).

- Nối instance đang chạy, không có thì khởi động mới; phát hiện tài liệu đã mở theo đường dẫn chuẩn hóa.
- Dữ liệu thử: bốn điểm trong plan (diện tích khoảng 77,72 m², cạnh 16,93 / 4,50 / 17,12 / 4,63 m).
- Nghiệm thu thật: chỉ trên DWG tạm; đóng không lưu; so SHA-256 file trước và sau.
- Fallback CMD + SCR chỉ nghiên cứu nếu COM không đáp ứng.

**Đã làm (01/12/2026)** — `infrastructure/autocad.py`, cổng `CadService` trong `application/ports.py`:

- Dùng `with AutoCADService() as cad:` trọn vẹn trên một luồng; ra khỏi khối thì giải phóng COM, AutoCAD vẫn mở.
- Gọi IDispatch trực tiếp (không qua wrapper dynamic của win32com vì nó biến "bận" thành `AttributeError`).
  Chỉ thử lại khi AutoCAD từ chối trước khi chạy; lỗi khác không thử lại để không vẽ hai lần.
- Chờ `IsQuiescent` trước khi mở/vẽ/zoom. `busy_timeout` 15 giây, `start_timeout` 120 giây.
- `check_location()` gọi **trước** `draw_polygon()`: cảnh báo đơn vị khác mét, thửa nằm ngoài phạm vi, nghi đảo
  trục; không sửa gì. Nằm trong phạm vi bản vẽ không chứng minh đúng hệ tọa độ.
- Lỗi là `CadError` (tiếng Việt); log chỉ có tên thao tác và HRESULT.
- Người dùng đã duyệt ba giả định CE-01 ở bảng cuối file.

**Test thật với AutoCAD 2024** (`tests/test_autocad_native.py`, bật bằng `XAYDUNGSO_TEST_AUTOCAD=1`): khởi động
mới và nối instance đang chạy; mở có quyền ghi (trước 09/12/2026: read-only), tái sử dụng, không mở trùng; Polyline kín đúng 4 đỉnh, 77,72 m²; zoom
đúng tâm; SHA-256 hai file DWG không đổi. Thử tay thêm: báo bận khi đang chạy lệnh LINE, UI event loop không bị chặn.

**Chưa kiểm chứng:** DWG thật và thửa thật; AutoCAD chạy quyền admin; phiên bản AutoCAD khác; máy không cài AutoCAD
(chỉ mock); hộp thoại modal khi mở file (thiếu font, proxy, recover) có thể giữ lời gọi COM tới khi người dùng đóng
hộp thoại; bản `.exe`.

## CE-02 — DWG Map Management

Bảng `ban_do`, migration 8:

```sql
CREATE TABLE ban_do (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ten_ban_do TEXT NOT NULL CHECK(length(trim(ten_ban_do)) > 0),
  duong_dan TEXT NOT NULL UNIQUE CHECK(length(trim(duong_dan)) > 0),
  mac_dinh INTEGER NOT NULL DEFAULT 0 CHECK(mac_dinh IN (0,1)),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE UNIQUE INDEX one_default_map ON ban_do(mac_dinh) WHERE mac_dinh=1;
```

- `duong_dan` tuyệt đối, giữ chữ hoa/thường để hiển thị. So trùng bằng đường dẫn chuẩn hóa theo Windows
  (`os.path.normcase`) trong cùng transaction `BEGIN IMMEDIATE` với thao tác ghi.
- `MapRepository`: create, get_by_id, get_all, update, delete, search, get_default, set_default.
- `MapService`: CRUD, chuẩn hóa, kiểm tra file, mặc định, mở qua `AutoCADService`.
- Sửa giữ nguyên `id`, `created_at`; cập nhật `updated_at`; kiểm tra đường dẫn mới. Chỉ đổi tên thì không bắt
  file phải còn tồn tại.
- Xóa: có xác nhận, hard delete, không đụng file vật lý, bỏ lựa chọn nếu đang chọn. Xóa bản đồ mặc định thì
  không còn mặc định (khác mẫu thông báo, vốn cấm xóa mẫu mặc định).
- Trạng thái kiểm tra ở luồng nền khi hiển thị/mở: `Sẵn sàng`, `Không tìm thấy file`,
  `Không có quyền truy cập`. Không tự xóa bản ghi.
- UI: trang Trích xuất tọa độ có hai tab; CE-02 làm tab Quản lý bản đồ (`CardDialog` thêm/sửa, `ConfirmBox`,
  mở/sửa/xóa/đặt mặc định). Tab Trích xuất làm ở CE-06, trước đó không hiện chức năng giả.
- Tên 8.3 (`CRAFTX~1`) được mở rộng khi thêm/sửa để không trùng file. Không nhận ra trùng qua ổ mạng ánh xạ so với
  UNC hoặc liên kết symlink.
- Hàng đợi tác vụ riêng (`CoordinatesPage.runner`); đóng app bị chặn khi hàng đợi này đang chạy.
- `MapsTab.maps_changed` phát danh sách mới sau mỗi lần tải/thêm/sửa/xóa/đặt mặc định; ComboBox CE-06 nối vào đây.
- Tìm kiếm không phân biệt hoa thường, kể cả chữ có dấu (`Map.matches`, dùng chung cho repository và bảng).
- Icon điều hướng tạm dùng `building` có sẵn trong bộ Fluent.
- Test: toàn bộ danh sách trong yêu cầu bổ sung; đồng bộ ComboBox test tín hiệu ở CE-02, widget ở CE-06.

**Đã kiểm tra (01/12/2026):** unit/integration và UI test; render native với dữ liệu tạm; từ bảng mở bản sao bản vẽ
mẫu bằng AutoCAD 2024 thật (read-only, lần hai tái sử dụng, `DBMOD`=0, SHA-256 không đổi). **Chưa:** database thật của
người dùng (vẫn v7, tự nâng khi mở app), ổ mạng, bản `.exe`. Nâng lên v8 rồi thì bản cài cũ (v7) sẽ từ chối mở
database: cần cài bản mới thay thế.

## CE-03 — Image Preprocessing

`ImagePreprocessor.preprocess/create_variants`; PNG, JPG/JPEG, BMP, clipboard; profile `original`,
`grayscale`, `enhanced`, `binary`. Không ghi đè ảnh gốc; test không mất dấu thập phân và đường dẫn tiếng Việt.

**Đã làm (01/12/2026)** — `infrastructure/image_preprocessing.py`, `presentation/clipboard_image.py`:

- `load_image`/`decode_image`: đọc bytes (đường dẫn tiếng Việt), EXIF, nền trong suốt thành trắng. **Từ chối file bị cắt
  cụt**, vì OpenCV sẽ âm thầm điền phần thiếu bằng nền. Giới hạn 80 MB và 80 triệu pixel.
- `preprocess`: chỉnh phối cảnh (bảng có kẻ), nghiêng tối đa 12°, phóng chữ nhỏ; gộp vào một ma trận và chỉ nội suy một
  lần. `to_source()` đưa bounding box về ảnh gốc. Nghiêng quá 12° thì giữ nguyên; ảnh xoay 90° không có EXIF dùng
  `rotate_quarter` (nút ở CE-06).
- `create_variants`: `original` là bản sao nguyên vẹn; ba profile còn lại dùng chung hình học.
- Khử nhiễu chỉ khi cần và trên ảnh **trước** khi phóng: sau khi phóng, nhiễu thành đốm giống dấu thập phân.
- `find_tables` trả các vùng ứng viên (có kẻ ưu tiên); vùng nào chứa tọa độ do CE-04 quyết định bằng nội dung.
- Tham số: `PreprocessSettings`. Clipboard nhận ảnh hoặc một file ảnh được sao chép.

**Đo trên ảnh tự sinh** (Times New Roman 12–40 px; nghiêng, phối cảnh, tối, nhạt, nhiễu, JPEG, mờ): góc còn lại ≤ 0,08°;
mọi dấu thập phân còn ở `enhanced`/`binary`; bảng có kẻ IoU ≥ 0,97; bảng không kẻ phủ hết chữ nhưng có thể gồm cả tiêu đề
bảng. Nhiễu σ = 40 vẫn sinh chấm giả ở `binary`: có cảnh báo. Ảnh 10,7 MP: 0,6 giây, có nhiễu 2,8 giây. Đây **không**
phải độ chính xác OCR và chưa có ảnh thật.

**Dependency:** `opencv-python-headless` 4.x (không kéo plugin Qt, RapidOCR dùng được) và `numpy`. Nếu CE-04 chọn PaddleOCR
thì phải thay bằng `opencv-contrib-python` 4.10.0.84, không cài song song hai biến thể. `cv2` 111 MB trên đĩa (gồm DLL
FFmpeg có thể loại khi đóng gói). qfluentwidgets tự import numpy khi có, nên app khởi động chậm thêm khoảng 0,16 giây;
worker nhắc nền không nạp numpy/cv2.

## CE-04 — OCR & Table Extraction

Lazy load một lần, model local, bảng có/không có đường kẻ, confidence từng ô, so sánh profile, OCR lại ô nghi
vấn. Các profile cho chữ số khác nhau thì đánh dấu nghi vấn.

**Đã làm (01/12/2026)** — `domain/coordinate_table.py` (thuần Python), `infrastructure/ocr.py`:

- Runtime: **RapidOCR 3.10 + ONNX Runtime 1.32**, model **PP-OCRv6** của PaddleOCR, đóng kèm trong gói (không tải).
  PaddlePaddle 3.3 mặc định lỗi oneDNN trên máy này; tắt oneDNN thì hơn 30 phút chưa xong 44 lượt đọc. Không đo được
  độ chính xác của PaddlePaddle.
- Đọc `original` và `enhanced`, so từng ô theo vị trí; rồi đọc lại từng ô cắt riêng từ `grayscale`. Giá trị hiển thị luôn
  là lần đọc đầu; mọi bất đồng, độ tin cậy < 0,97 hoặc hàng chỉ một lần thấy đều thành **nghi vấn**. Không bỏ phiếu.
- Ảnh kém (chữ nhỏ, nhiễu, thiếu tiêu đề, hoặc trên 10% ô nghi vấn) thì **mọi ô** bị đánh dấu, vì các lần đọc có thể cùng
  sai giống nhau khi ảnh đã mất thông tin.
- Cột xác định bằng tiêu đề X/Y (kể cả ký tự cùng hình dạng: `×`, `γ`). Không có tiêu đề: đoán theo độ lớn, có cảnh báo.
- Hỗ trợ hai khối cạnh nhau, khối xếp chồng, ô thiếu, hai ô dính một dòng.
- Tối đa 4 luồng CPU. Ngưỡng 0,97 và 10% do agent chọn theo benchmark tự sinh.

## CE-05 — Coordinate Processing

`CoordinatePoint(index, x, y)` dùng `Decimal`; CAD `(x, y)` = địa chính `(Y, X)`. Parse, kiểm tra
thiếu/trùng/định dạng/bất thường/tự cắt; xuất clipboard dạng lệnh `PL`. Cảnh báo, không sửa.

**Đã làm** — `domain/coordinate_parser.py`. Chỉ nhận số có một cách hiểu: `407.194` và `2.314.219` (không rõ nghìn hay thập
phân) bị từ chối, chữ `O`/`l` không được đổi thành số. Lỗi thì chặn; khoảng bất thường, trùng, tự cắt, lệch số chữ số chỉ
cảnh báo. Ngưỡng (X 0,8–2,7 triệu; Y 0,1–1,1 triệu; cạnh > 10 lần trung vị và > 200 m) do agent chọn, **cần duyệt**.

## CE-06 — UI/UX

Hai panel theo plan. ComboBox bản đồ đã lưu thay trường chọn DWG; tự chọn bản đồ mặc định khi vào module, tự
cập nhật khi thêm/sửa/xóa (giữ lựa chọn theo ID). Nút mở AutoCAD chỉ bật khi dữ liệu hợp lệ, đã xác nhận và đã
chọn bản đồ hợp lệ. Sửa bất kỳ ô nào sẽ hủy xác nhận. Trạng thái: Idle, Image Loaded, Processing,
Review Required, Ready, Opening AutoCAD, Error.

**Đã làm** — `presentation/{extraction_tab,image_view,coordinate_table}.py`. Chọn ô thì khung cam chỉ vị trí ô đó trên ảnh.
Đổi ảnh, xoay, trích xuất lại hay xóa đều hỏi trước khi bỏ kết quả. Cho sao chép khi hợp lệ nhưng chưa xác nhận (có nhắc).

## CE-07 — System Integration

`CoordinateExtractionService` nối toàn luồng. Mở AutoCAD: validate → lấy bản đồ theo ID → kiểm tra lại đường
dẫn → mở → vẽ theo Y, X đã xác nhận → zoom; không lưu.

**Đã làm** — `application/coordinate_extraction.py`, `infrastructure/image_tools.py` (nạp OpenCV/OCR lần đầu dùng). Có cảnh báo
vị trí thì mở bản đồ nhưng **chưa vẽ**, hỏi người dùng rồi mới vẽ. Đã thử thật: dán Ctrl+V → OCR → AutoCAD 2024 → Polyline
kín đúng 4 đỉnh, zoom đúng, SHA-256 DWG không đổi.

## CE-08 — Testing & Deployment

Unit/integration test, OCR benchmark (CER, exact match tọa độ/hàng, đảo X/Y, tỷ lệ kiểm tra tay, latency, RAM),
đóng gói onedir + Inno Setup, thử trên Windows không Python và không internet. Không nêu độ chính xác khi chưa
có benchmark.

**Đã làm (01/12/2026):**

| Bộ ảnh **tự sinh** | Ô đúng | Ô sai | Sai mà không đánh dấu | Ô đánh dấu |
|---|---|---|---|---|
| Thường: 99 ảnh, 12–24 px, nghiêng/tối/nhiễu/JPEG/mờ/phối cảnh | 1312/1312 | 0 | 0 | 291 (22%) |
| Rất khó: 75 ảnh, thu nhỏ, JPEG 12, nhòe, nhiễu σ 45 | 741/984 | 163 hiển thị, 80 không hiển thị | **0** ô hiển thị | 732 |

80 ô không hiển thị: 6 ảnh báo không tìm thấy bảng, 2 hàng sót ở ảnh đã bị đánh dấu toàn bộ. X/Y không đảo ở ảnh nào.
Thời gian 3–5 giây/ảnh, tới 13–29 giây khi CPU bị giảm xung; RAM đỉnh khoảng 450 MB. **Chưa có ảnh thật nên không được
coi đây là độ chính xác thực tế.** Chấm bằng ảnh thật: `tools/ocr_benchmark.py` (CER, exact match, đảo X/Y, theo profile).

Đóng gói: `dist/ce/XayDungSo` 295 MB, `dist/ce/xaydungso_setup.exe` 99 MB (trước: 98 / 29 MB); đã bỏ DLL FFmpeg 30 MB. Exe tự
kiểm tra cùng tham số build chạy được OCR và mở DWG khi chặn mạng, PATH không có Python; exe thật mở được, tạo schema v8.

**Chưa kiểm chứng:** cài bằng `setup.exe` (không chạy để khỏi đụng bản cài và lối tắt nhắc nền của người dùng), máy Windows
sạch không có Python/VC++, ảnh thật, DWG thật, AutoCAD chưa cài (chỉ mock).

## Hướng dẫn sử dụng

1. **Quản lý bản đồ** → *Thêm bản đồ*: chọn file DWG, đặt tên; *Đặt mặc định* nếu muốn.
2. **Trích xuất tọa độ**: kéo thả, *Chọn ảnh* hoặc Ctrl+V. Ảnh nằm ngang thì *Xoay 90°*; ảnh có nhiều bảng thì kéo chuột
   chọn vùng bảng tọa độ. *Xóa ảnh* (cạnh *Dán ảnh*) bỏ ảnh đang mở cùng kết quả của nó (hỏi trước nếu đã có tọa độ);
   file ảnh không bị xóa.
3. *Trích xuất*, rồi đối chiếu từng số. Ô vàng là nghi vấn, ô đỏ là lỗi; rê chuột xem lý do, nhấp đúp để sửa.
4. Đánh dấu *Tôi đã đối chiếu…*, chọn bản đồ, *Mở AutoCAD*. Bản đồ mở có quyền ghi nhưng app không bao giờ tự lưu;
   đường vẽ nằm trong bản đồ, đừng lưu (chọn "No" khi đóng) nếu không muốn giữ.

## Definition of Done

1. Nhận ảnh từ file hoặc clipboard.
2. Trích xuất được bảng tọa độ.
3. Hiển thị cột X, Y; xuất sang CAD theo thứ tự Y, X.
4. Sửa được kết quả; chỉ dữ liệu đã xác nhận được gửi sang CAD.
5. Copy được tọa độ.
6. CRUD bản đồ đầy đủ, bền vững trong SQLite sau khi khởi động lại.
7. Tối đa một bản đồ mặc định; tự chọn khi vào module.
8. Không thêm trùng đường dẫn; xóa bản ghi không xóa file DWG.
9. ComboBox đồng bộ với danh sách bản đồ.
10. Mở đúng DWG được chọn, không mở trùng; mở trực tiếp từ quản lý bản đồ không vẽ.
11. Vẽ được đường bao kín và zoom đúng vị trí.
12. Không tự động lưu vào DWG.
13. Hoạt động offline, không treo giao diện.
14. Không ảnh hưởng module hiện tại; database v7 nâng cấp không mất dữ liệu.
15. Có unit test, tài liệu hướng dẫn; đã kiểm thử thật trên Windows với AutoCAD.

## Quyết định đã thay thế

| Trước | Hiện tại |
|---|---|
| Bảng kết quả: STT, Y, X | STT, **X, Y** (người dùng, 01/12/2026) |
| Mở DWG chưa mở sẵn ở chế độ read-only (CE-01) | Mở có quyền ghi; vẫn không tự lưu; sau khi vẽ luôn nhắc lưu sẽ giữ đường vẽ (người dùng, 09/12/2026) |
| Clipboard mỗi dòng một cặp `Y,X`; `autocad_script` xuất `_PLINE`…`_Close` | Một dòng `PL Y,X Y,X …` kết thúc bằng điểm đầu; danh sách đã khép kín thì không lặp thêm. Không có ký tự xuống dòng ở cuối: dán xong nhấn Enter hai lần (nhận điểm cuối, kết thúc lệnh) (người dùng, 01/12/2026) |

## Giả định và TBD

| Nội dung | Đề xuất | Cần trước |
|---|---|---|
| Mở DWG chưa mở sẵn | **Đã duyệt:** có quyền ghi (thay read-only, 09/12/2026) | CE-01 |
| DWG đang mở sẵn | **Đã duyệt:** tái sử dụng, cảnh báo Polyline nằm trong bản vẽ đang có quyền ghi | CE-01 |
| Vẽ nhiều lần | **Đã duyệt:** mỗi lần thêm một Polyline trên layer hiện hành; không xóa đối tượng cũ | CE-01 |
| DWG thật và thửa mẫu đã biết vị trí | Người dùng cung cấp để đối chiếu hệ tọa độ, đơn vị | Nghiệm thu CE-01 |
| Ảnh bảng thật và tọa độ đã đối chiếu | Người dùng cung cấp (nên che thông tin cá nhân) | CE-04 |
| PaddleOCR hay RapidOCR | **Đã chọn** RapidOCR (model PP-OCR), chờ người dùng xác nhận | CE-04 |
| Ngưỡng "bất thường" (khoảng cách, confidence) | Giá trị tạm do agent chọn, cần duyệt | Nghiệm thu |
