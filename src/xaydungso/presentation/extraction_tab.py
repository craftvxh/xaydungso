"""Trích xuất tọa độ: image on the left, coordinates to check on the right."""

from enum import Enum

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QSplitter,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    CheckBox,
    ComboBox,
    IndeterminateProgressBar,
    PrimaryPushButton,
    PushButton,
    TransparentPushButton,
)

from xaydungso.application.ports import CadError
from xaydungso.domain.coordinate_parser import clipboard_text
from xaydungso.domain.maps import MapStatus
from xaydungso.domain.records import ValidationError
from xaydungso.presentation.clipboard_image import read_clipboard
from xaydungso.presentation.components import OutlineChip
from xaydungso.presentation.confirm import ConfirmBox
from xaydungso.presentation.coordinate_table import CoordinateTable
from xaydungso.presentation.icons import Icon
from xaydungso.presentation.image_view import ImageView
from xaydungso.presentation.record_widgets import compact_checkbox
from xaydungso.presentation.theme import (
    ITEM_SPACING,
    PANEL_PADDING,
    PANEL_SPACING,
    SPLITTER,
    SPLITTER_WIDTH,
    style_button,
    styled,
)

FAILED = "Không thực hiện được. Hãy thử lại."

SHEET = (
    """
QLabel { background: transparent; color: @ink; font-size: @fs_body; }
QFrame[role="panel"] { background: @surface; border: 1px solid @border;
    border-radius: @r_panel; }
QLabel[role="panelTitle"] { font-size: @fs_heading; font-weight: 600; }
QLabel[role="muted"] { color: @text_secondary; font-size: @fs_small; }
QLabel#extractIssues { color: @warning; font-size: @fs_small; }
QLabel#extractIssues[error="true"] { color: @danger; }
"""
    + SPLITTER
)


class State(Enum):
    IDLE = "Chưa có ảnh"
    LOADED = "Đã có ảnh"
    PROCESSING = "Đang xử lý…"
    REVIEW = "Cần kiểm tra"
    READY = "Sẵn sàng"
    OPENING = "Đang mở AutoCAD…"
    ERROR = "Có lỗi"


STATE_TONES = {
    State.PROCESSING: "info",
    State.OPENING: "info",
    State.REVIEW: "warning",
    State.READY: "success",
    State.ERROR: "danger",
}


class ExtractionTab(QWidget):
    message = pyqtSignal(str)

    def __init__(self, service, runner, parent=None):
        super().__init__(parent)
        self.setObjectName("extractionTab")
        self.service, self.runner = service, runner
        self.image = None
        self.state = State.IDLE
        self.working = False
        self.notes = ()  # Warnings of the last extraction.
        self.maps = []
        self.map_id = None
        styled(self, SHEET)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(ITEM_SPACING)
        self.progress = IndeterminateProgressBar(self, start=False)
        self.progress.hide()
        layout.addWidget(self.progress)
        split = QSplitter(Qt.Orientation.Horizontal, self)
        split.setHandleWidth(SPLITTER_WIDTH)
        split.setChildrenCollapsible(False)
        split.addWidget(self._image_panel())
        split.addWidget(self._result_panel())
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 1)
        split.setSizes([1000, 1000])  # 50:50 of whatever width it gets.
        layout.addWidget(split, 1)

        paste = QShortcut(QKeySequence.StandardKey.Paste, self)
        paste.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        paste.activated.connect(self.paste)
        self.view.dropped.connect(self.load_file)
        self.view.area_changed.connect(self._update)
        self.table.edited.connect(self._edited)
        self.table.cell_selected.connect(self._show_cell)
        self.confirm.stateChanged.connect(lambda _: self._update())
        self.map_box.currentIndexChanged.connect(self._map_chosen)
        self._offset = (0, 0)  # Of the recognized area inside the image.
        self._update()

    # Layout ---------------------------------------------------------------------

    def _panel(self, title):
        panel = QFrame(self)
        panel.setProperty("role", "panel")
        box = QVBoxLayout(panel)
        box.setContentsMargins(*(PANEL_PADDING,) * 4)
        box.setSpacing(PANEL_SPACING)
        label = QLabel(title, panel)
        label.setProperty("role", "panelTitle")
        head = QHBoxLayout()
        head.addWidget(label)
        head.addStretch()
        box.addLayout(head)
        return panel, box, head

    def _image_panel(self):
        panel, box, head = self._panel("Ảnh bảng tọa độ")
        self.choose_button = PushButton(Icon.FOLDER, "Chọn ảnh", panel)
        self.paste_button = TransparentPushButton("Dán ảnh", panel)
        self.paste_button.setToolTip("Ctrl+V")
        self.remove_image_button = TransparentPushButton("Xóa ảnh", panel)
        self.remove_image_button.setToolTip("Bỏ ảnh đang mở (không xóa file ảnh)")
        head.addWidget(self.remove_image_button)
        head.addWidget(self.paste_button)
        head.addWidget(self.choose_button)
        self.view = ImageView(panel)
        box.addWidget(self.view, 1)
        tools = QHBoxLayout()
        tools.setSpacing(6)
        self.zoom_in = TransparentPushButton("Phóng to", panel)
        self.zoom_out = TransparentPushButton("Thu nhỏ", panel)
        self.zoom_fit = TransparentPushButton("Vừa khung", panel)
        self.rotate_button = TransparentPushButton("Xoay 90°", panel)
        for button in (self.zoom_in, self.zoom_out, self.zoom_fit, self.rotate_button):
            tools.addWidget(button)
        tools.addStretch()
        box.addLayout(tools)
        foot = QHBoxLayout()
        self.area_label = QLabel(panel)
        self.area_label.setProperty("role", "muted")
        self.area_label.setWordWrap(True)
        self.area_button = TransparentPushButton("Bỏ vùng chọn", panel)
        self.extract_button = PrimaryPushButton("Trích xuất", panel)
        style_button(self.extract_button, "primary")
        foot.addWidget(self.area_label, 1)
        foot.addWidget(self.area_button)
        foot.addWidget(self.extract_button)
        box.addLayout(foot)
        self.choose_button.clicked.connect(self.choose)
        self.paste_button.clicked.connect(self.paste)
        self.remove_image_button.clicked.connect(self.remove_image)
        self.zoom_in.clicked.connect(lambda: self.view.zoom(1.25))
        self.zoom_out.clicked.connect(lambda: self.view.zoom(0.8))
        self.zoom_fit.clicked.connect(self.view.fit)
        self.rotate_button.clicked.connect(self.rotate)
        self.area_button.clicked.connect(self.view.clear_area)
        self.extract_button.clicked.connect(self.extract)
        panel.setMinimumWidth(360)
        return panel

    def _result_panel(self):
        panel, box, head = self._panel("Kết quả trích xuất")
        self.state_label = OutlineChip("", "neutral", panel)
        head.addWidget(self.state_label)
        self.table = CoordinateTable(panel)
        box.addWidget(self.table, 1)
        tools = QHBoxLayout()
        tools.setSpacing(6)
        self.add_button = TransparentPushButton(Icon.ADD, "Thêm điểm", panel)
        self.remove_button = TransparentPushButton(Icon.DELETE, "Xóa điểm", panel)
        self.clear_button = TransparentPushButton("Xóa kết quả", panel)
        for button in (self.add_button, self.remove_button, self.clear_button):
            tools.addWidget(button)
        tools.addStretch()
        box.addLayout(tools)
        self.issues = QLabel(panel)
        self.issues.setObjectName("extractIssues")
        self.issues.setWordWrap(True)
        self.issues.setTextFormat(Qt.TextFormat.PlainText)
        box.addWidget(self.issues)
        self.confirm = compact_checkbox(
            CheckBox("Tôi đã đối chiếu tất cả tọa độ với ảnh gốc", panel)
        )
        box.addWidget(self.confirm)
        map_row = QHBoxLayout()
        map_label = QLabel("Bản đồ", panel)
        self.map_box = ComboBox(panel)
        self.map_box.setPlaceholderText("Chọn bản đồ")
        map_row.addWidget(map_label)
        map_row.addWidget(self.map_box, 1)
        box.addLayout(map_row)
        self.map_path = QLabel(panel)
        self.map_path.setProperty("role", "muted")
        self.map_path.setWordWrap(True)
        self.map_path.setTextFormat(Qt.TextFormat.PlainText)
        box.addWidget(self.map_path)
        actions = QHBoxLayout()
        self.copy_button = PushButton("Sao chép lệnh PL", panel)
        self.copy_button.setToolTip("Dán vào dòng lệnh AutoCAD rồi nhấn Enter hai lần")
        self.open_button = PrimaryPushButton("Mở AutoCAD", panel)
        actions.addStretch()
        actions.addWidget(self.copy_button)
        actions.addWidget(self.open_button)
        box.addLayout(actions)
        self.add_button.clicked.connect(self.table.add_point)
        self.remove_button.clicked.connect(self.table.remove_point)
        self.clear_button.clicked.connect(self.clear)
        self.copy_button.clicked.connect(self.copy)
        self.open_button.clicked.connect(lambda: self.open())
        panel.setMinimumWidth(380)
        return panel

    # State ----------------------------------------------------------------------

    def _run(self, state, function, success, text=""):
        if self.working:
            return
        self.working = True
        self._set(state)
        self.message.emit(text)

        def done(result):
            self._stop()
            success(result)
            self._update()

        def failed(error):
            self._stop()
            known = isinstance(error, (ValidationError, CadError))
            self._set(State.ERROR)
            self.message.emit(str(error) if known else FAILED)
            self._buttons()

        self.progress.show()
        self.progress.start()
        self.runner.submit(function, done, failed)

    def _stop(self):
        self.working = False
        self.progress.stop()
        self.progress.hide()

    def _set(self, state):
        self.state = state
        self.state_label.set(state.value, STATE_TONES.get(state, "neutral"))
        self._buttons()

    def _update(self):
        """Recompute the state from what is on screen."""
        if self.working:
            return
        self._show_issues()
        if self.table.points:
            ready = self.table.checked.valid and self.confirm.isChecked()
            self._set(State.READY if ready else State.REVIEW)
        else:
            self._set(State.IDLE if self.image is None else State.LOADED)

    def _buttons(self):
        idle, has_image = not self.working, self.image is not None
        points, valid = bool(self.table.points), self.table.checked.valid
        for widget in (
            self.choose_button,
            self.paste_button,
            self.add_button,
            self.table,
            self.map_box,
        ):
            widget.setEnabled(idle)
        self.view.setAcceptDrops(idle)
        for button in (
            self.zoom_in,
            self.zoom_out,
            self.zoom_fit,
            self.rotate_button,
            self.extract_button,
            self.remove_image_button,
        ):
            button.setEnabled(idle and has_image)
        area = self.view.selected_area()
        self.area_button.setVisible(area is not None)
        self.area_button.setEnabled(idle)
        self.area_label.setText(
            "Chỉ trích xuất trong vùng đã chọn."
            if area
            else "Kéo chuột trên ảnh để chọn vùng bảng nếu cần."
            if has_image
            else ""
        )
        self.remove_button.setEnabled(idle and points)
        self.clear_button.setEnabled(idle and points)
        self.copy_button.setEnabled(idle and valid)
        self.confirm.setEnabled(idle and valid)
        self.open_button.setEnabled(
            idle and valid and self.confirm.isChecked() and self._map_ready()
        )

    def _show_issues(self):
        checked = self.table.checked
        lines = list(self.notes)
        if self.table.points:
            lines += [i.message for i in checked.issues if i.row is None]
            rows = sorted({i.row + 1 for i in checked.issues if i.row is not None})
            if rows:
                lines.append(
                    "Cần xem lại điểm: " + ", ".join(str(row) for row in rows) + "."
                )
            doubts = self.table.doubts()
            if doubts:
                lines.append(
                    f"{doubts} ô nghi vấn (tô màu). Chọn ô để xem vị trí trên ảnh, "
                    "rê chuột để xem lý do."
                )
        error = bool(self.table.points) and not checked.valid
        self.issues.setProperty("error", error)
        self.issues.style().unpolish(self.issues)
        self.issues.style().polish(self.issues)
        self.issues.setText("\n".join(dict.fromkeys(lines)))
        self.issues.setVisible(bool(lines))

    def _edited(self):
        self.confirm.setChecked(False)  # Any change needs a new confirmation.
        self._update()

    def _show_cell(self, box):
        if box is not None:
            dx, dy = self._offset
            box = (box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy)
        self.view.highlight(box)

    # Image ----------------------------------------------------------------------

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Chọn ảnh bảng tọa độ", "", "Ảnh (*.png *.jpg *.jpeg *.bmp)"
        )
        if path:
            self.load_file(path)

    def paste(self):
        if self.working:
            return
        try:
            pasted = read_clipboard(QApplication.clipboard().mimeData())
        except ValidationError as error:
            self.message.emit(str(error))
            return
        if pasted.path is not None:
            self.load_file(pasted.path)
        else:
            self._load(lambda: self.service.load_bytes(pasted.data))

    def load_file(self, path):
        self._load(lambda: self.service.load_file(path))

    def _load(self, function):
        if not self._may_discard():
            return
        self._run(State.PROCESSING, function, self._loaded)

    def _loaded(self, image):
        self.image = image
        self._reset()
        self.view.show_image(image)

    def _may_discard(self):
        """Ask before throwing away coordinates that may have been corrected."""
        if not self.table.points or self.working:
            return not self.working
        box = ConfirmBox(
            "Bỏ kết quả hiện tại?",
            "Các tọa độ đang hiển thị, gồm cả phần đã sửa, sẽ bị xóa.",
            self.window(),
            yes="Bỏ kết quả",
            no="Giữ lại",
        )
        return bool(box.exec())

    def _reset(self):
        self.notes = ()
        self._offset = (0, 0)
        self.confirm.setChecked(False)
        self.table.set_table(None)
        self.view.highlight(None)

    def remove_image(self):
        """Back to no image; its coordinates go too (asked first if any)."""
        if self.image is None or not self._may_discard():
            return
        self.image = None
        self._reset()
        self.view.show_image(None)
        self.message.emit("")
        self._update()

    def rotate(self):
        if self.image is None or not self._may_discard():
            return
        self._loaded(self.service.rotate(self.image, 1))
        self._update()

    def extract(self):
        if self.image is None or not self._may_discard():
            return
        image, area = self.image, self.view.selected_area()
        self._reset()

        def show(table):
            self._offset = area[:2] if area else (0, 0)
            self.notes = table.warnings
            self.table.set_table(table)
            self.message.emit(
                f"Đã đọc {len(table.rows)} điểm. Hãy đối chiếu từng số với ảnh."
            )

        self._run(
            State.PROCESSING,
            lambda: self.service.extract(image, area),
            show,
            "Đang trích xuất tọa độ…",
        )

    def clear(self):
        if self._may_discard():
            self._reset()
            self._update()

    # Maps -----------------------------------------------------------------------

    def set_maps(self, items):
        """New list from Quản lý bản đồ; the choice follows the map's id."""
        first = not self.maps
        self.maps = list(items)
        ids = [i.map.id for i in self.maps]
        if self.map_id is not None and self.map_id not in ids:
            self.map_id = None  # Deleted: choose again.
        elif self.map_id is None and first:
            self.select_default()
        self.map_box.blockSignals(True)
        self.map_box.clear()
        for item in self.maps:
            suffix = "" if item.status is MapStatus.AVAILABLE else " (không mở được)"
            default = " — mặc định" if item.map.is_default else ""
            self.map_box.addItem(item.map.name + default + suffix)
        # -1 shows the placeholder.
        self.map_box.setCurrentIndex(
            ids.index(self.map_id) if self.map_id in ids else -1
        )
        self.map_box.blockSignals(False)
        self._map_changed()

    def select_default(self):
        if self.map_id is None:
            default = next((i for i in self.maps if i.map.is_default), None)
            self.map_id = default.map.id if default else None

    def _map_chosen(self, index):
        if 0 <= index < len(self.maps):
            self.map_id = self.maps[index].map.id
        self._map_changed()

    def _map(self):
        return next((i for i in self.maps if i.map.id == self.map_id), None)

    def _map_ready(self):
        item = self._map()
        return item is not None and item.status is MapStatus.AVAILABLE

    def _map_changed(self):
        item = self._map()
        if item is None:
            text = (
                "Chưa chọn bản đồ."
                if self.maps
                else "Chưa có bản đồ. Hãy thêm ở tab Quản lý bản đồ."
            )
        elif item.status is MapStatus.AVAILABLE:
            text = item.map.path
        else:
            text = f"{item.status.value}: {item.map.path}"
        self.map_path.setText(text)
        self._buttons()

    # Results --------------------------------------------------------------------

    def copy(self):
        checked = self.table.checked
        if not checked.valid:
            return
        QApplication.clipboard().setText(clipboard_text(checked.points))
        text = f"Đã sao chép {len(checked.points)} điểm thành lệnh PL."
        if not self.confirm.isChecked():
            text += " Lưu ý: tọa độ chưa được xác nhận."
        self.message.emit(text)

    def open(self, accept_location=False):
        item = self._map()
        valid = self.table.checked.valid and self.confirm.isChecked()
        if item is None or not valid:
            return
        # A copy taken now: exactly what the user confirmed.
        rows, map_id = list(self.table.rows()), item.map.id

        def opened(result):
            if result.drawn:
                text = f"Đã vẽ thửa đất trên “{item.map.name}”. Bản vẽ chưa được lưu."
                if result.already_open:
                    text += (
                        " Bản vẽ này đang mở sẵn: nếu bạn lưu nó trong AutoCAD, "
                        "đường vẽ sẽ được lưu theo."
                    )
                self.message.emit(text)
                return
            box = ConfirmBox(
                "Vị trí cần kiểm tra",
                "\n".join(result.warnings) + "\n\nBạn vẫn muốn vẽ và phóng tới?",
                self.window(),
                yes="Vẫn vẽ",
                no="Không vẽ",
            )
            if box.exec():
                self.open(accept_location=True)
            else:
                self.message.emit("Đã mở bản đồ, chưa vẽ gì.")

        self._run(
            State.OPENING,
            lambda: self.service.open_in_autocad(
                map_id, rows, accept_location=accept_location
            ),
            opened,
            "Đang mở AutoCAD. Lần đầu có thể mất khoảng một phút…",
        )
