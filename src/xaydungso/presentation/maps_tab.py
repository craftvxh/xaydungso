"""Trích xuất tọa độ > Quản lý bản đồ: the registered DWG maps."""

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    PrimaryPushButton,
    SearchLineEdit,
    TableWidget,
    TransparentPushButton,
    TransparentToolButton,
)

from xaydungso.application.ports import CadError
from xaydungso.domain.maps import MapStatus
from xaydungso.domain.records import ValidationError
from xaydungso.presentation.components import (
    TEXT_INSET,
    EmptyState,
    OutlineChip,
    cell_holder,
    minimal_table,
)
from xaydungso.presentation.confirm import ConfirmBox
from xaydungso.presentation.icons import Icon
from xaydungso.presentation.map_dialog import MapDialog
from xaydungso.presentation.theme import (
    ITEM_SPACING,
    PAGE_SPACING,
    style_button,
    styled,
)

HEADERS = ("TÊN BẢN ĐỒ", "ĐƯỜNG DẪN", "TRẠNG THÁI FILE", "MẶC ĐỊNH", "THAO TÁC")
NAME, PATH, STATUS, DEFAULT, ACTIONS = range(5)
WIDTHS = {NAME: 200, STATUS: 190, DEFAULT: 140, ACTIONS: 190}
FAILED = "Không thực hiện được. Hãy thử lại."

SHEET = """
QLabel { background: transparent; color: @ink; font-size: @fs_body; }
QFrame#mapsCard { background: @surface; border: 1px solid @border;
    border-radius: @r_panel; }
QLabel#mapsCount { color: @text_secondary; font-size: @fs_small; }
"""
STATUS_TONES = {
    MapStatus.AVAILABLE: "success",
    MapStatus.MISSING: "danger",
    MapStatus.DENIED: "warning",
}


class MapsTab(QWidget):
    # All maps (list of MapItem) after every load, for map choosers.
    maps_changed = pyqtSignal(object)
    message = pyqtSignal(str)

    def __init__(self, service, runner, parent=None):
        super().__init__(parent)
        self.setObjectName("mapsTab")
        self.service, self.runner = service, runner
        self.items, self.shown, self.actions = [], [], []
        self.editor = None
        self.working = False  # A user action is running.
        styled(self, SHEET)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(PAGE_SPACING)
        bar = QHBoxLayout()
        bar.setSpacing(ITEM_SPACING)
        self.search = SearchLineEdit(self)
        self.search.setPlaceholderText("Tìm tên hoặc đường dẫn bản đồ...")
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(280)
        self.search.setMaximumWidth(420)
        self.count = QLabel(self)
        self.count.setObjectName("mapsCount")
        self.refresh_button = TransparentPushButton(Icon.SYNC, "Tải lại", self)
        self.add_button = PrimaryPushButton(Icon.ADD, "Thêm bản đồ", self)
        bar.addWidget(self.search, 1)
        bar.addWidget(self.count)
        bar.addStretch()
        bar.addWidget(self.refresh_button)
        bar.addWidget(self.add_button)
        layout.addLayout(bar)

        card = QFrame(self)
        card.setObjectName("mapsCard")
        box = QVBoxLayout(card)
        box.setContentsMargins(1, 1, 1, 1)
        self.table = self._table(card)
        self.empty = EmptyState(card)
        box.addWidget(self.table, 1)
        box.addWidget(self.empty, 1)
        layout.addWidget(card, 1)

        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.setInterval(250)
        self.debounce.timeout.connect(self._show)
        self.search.textChanged.connect(lambda _: self.debounce.start())
        self.refresh_button.clicked.connect(lambda: self.refresh())
        self.add_button.clicked.connect(lambda: self.edit(None))
        self._show()

    def _table(self, parent):
        table = TableWidget(parent)
        table.setColumnCount(len(HEADERS))
        table.setHorizontalHeaderLabels(HEADERS)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        minimal_table(table)
        header = table.horizontalHeader()
        for column, width in WIDTHS.items():
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
            header.resizeSection(column, width)
        header.setSectionResizeMode(PATH, QHeaderView.ResizeMode.Stretch)
        return table

    # Data -----------------------------------------------------------------------

    def refresh(self):
        self.runner.submit(self.service.list, self._loaded, self._failed)

    def _loaded(self, items):
        if items == self.items:
            # Same maps and file states: keep the rows (a rebuild costs ~60 ms).
            self._enable()
        else:
            self.items = items
            self._show()
        self.maps_changed.emit(items)

    def _failed(self, error):
        known = isinstance(error, (ValidationError, CadError))
        self.message.emit(str(error) if known else FAILED)

    def _show(self):
        selected = self.selected_id()
        self.shown = [
            item for item in self.items if item.map.matches(self.search.text())
        ]
        self.actions = []
        self.table.clearSelection()
        self.table.setRowCount(0)
        self.table.setRowCount(len(self.shown))
        for row, item in enumerate(self.shown):
            self._fill(row, item)
            if item.map.id == selected:
                self.table.selectRow(row)
        self.count.setText(f"{len(self.items)} bản đồ")
        self.table.setVisible(bool(self.shown))
        if self.shown:
            self.empty.clear()
        elif self.items:
            self.empty.show_state(
                Icon.VIEW,
                "",
                "Không có bản đồ phù hợp.",
                "Thử tên hoặc đường dẫn khác.",
            )
        else:
            self.empty.show_state(
                Icon.LAYOUT,
                "",
                "Chưa có bản đồ",
                "Nhấn “Thêm bản đồ” để chọn file DWG.",
            )
        self._enable()

    def selected_id(self):
        """Read from the row itself: `shown` may already hold newer data."""
        rows = self.table.selectionModel().selectedRows(NAME)
        return rows[0].data(Qt.ItemDataRole.UserRole) if rows else None

    def _fill(self, row, item):
        for column, text in ((NAME, item.map.name), (PATH, item.map.path)):
            cell = QTableWidgetItem(text)
            cell.setToolTip(text)
            cell.setData(Qt.ItemDataRole.UserRole, item.map.id)
            self.table.setItem(row, column, cell)
        for column in (STATUS, DEFAULT, ACTIONS):
            self.table.setItem(row, column, QTableWidgetItem())
        status = OutlineChip(item.status.value, STATUS_TONES[item.status])
        self.table.setCellWidget(row, STATUS, cell_holder(status))
        if item.map.is_default:
            default = OutlineChip("Mặc định", "neutral")
        else:
            default = TransparentPushButton("Đặt mặc định")
            style_button(default, "tertiary", compact=True)
            default.clicked.connect(lambda: self.set_default(item))
            self.actions.append(default)
        # Buttons have their own 12px padding: start them at the cell edge so
        # their text lines up with the column heading, like the chips.
        inset = TEXT_INSET if item.map.is_default else 0
        self.table.setCellWidget(row, DEFAULT, cell_holder(default, left=inset))
        open_button = TransparentPushButton(Icon.VIEW, "Mở")
        open_button.setToolTip("Mở bản đồ trong AutoCAD")
        open_button.clicked.connect(lambda: self.open(item))
        edit_button = TransparentToolButton(Icon.EDIT)
        edit_button.setToolTip("Sửa tên hoặc đường dẫn")
        edit_button.clicked.connect(lambda: self.edit(item.map))
        delete_button = TransparentToolButton(Icon.DELETE)
        delete_button.setToolTip("Xóa khỏi danh sách (không xóa file DWG)")
        delete_button.clicked.connect(lambda: self.delete(item))
        buttons = (open_button, edit_button, delete_button)
        self.actions.extend(buttons)
        for button in buttons:
            style_button(button, "tertiary", compact=True)
        self.table.setCellWidget(row, ACTIONS, cell_holder(*buttons, left=0))

    def _enable(self):
        for button in (*self.actions, self.add_button, self.refresh_button):
            button.setEnabled(not self.working)

    # Actions --------------------------------------------------------------------

    def _run(self, function, success, *, start="", failure=None):
        self.working = True
        self._enable()
        self.message.emit(start)

        def finish(handler, value):
            self.working = False
            self._enable()
            handler(value)
            self.refresh()  # After errors too: the file may have moved.

        self.runner.submit(
            function,
            lambda result: finish(success, result),
            lambda error: finish(failure or self._failed, error),
        )

    def edit(self, item):
        if self.working:
            return
        dialog = self.editor = MapDialog(item, self.window())

        def save(value):
            name, path = value

            def saved(_):
                dialog.set_saving(False)
                dialog.accept()
                self.message.emit(f"Đã lưu bản đồ “{name}”.")

            def failed(error):
                dialog.set_saving(False)
                known = isinstance(error, ValidationError)
                dialog.error.setText(str(error) if known else FAILED)

            def store():
                if item is None:
                    return self.service.create(name, path)
                return self.service.update(item.id, name, path)

            self._run(store, saved, failure=failed)

        dialog.submitted.connect(save)
        dialog.exec()
        dialog.deleteLater()
        self.editor = None

    def delete(self, item):
        box = ConfirmBox(
            "Xóa bản đồ khỏi danh sách?",
            f"Bản đồ “{item.map.name}” sẽ bị xóa vĩnh viễn khỏi danh sách. "
            "File DWG trên máy được giữ nguyên.",
            self.window(),
            yes="Xóa bản đồ",
            no="Giữ lại",
        )
        if box.exec():
            self._run(
                lambda: self.service.delete(item.map.id),
                lambda _: self.message.emit(
                    f"Đã xóa “{item.map.name}” khỏi danh sách. File DWG vẫn được giữ."
                ),
            )

    def set_default(self, item):
        self._run(
            lambda: self.service.set_default(item.map.id),
            lambda _: self.message.emit(f"Đã đặt “{item.map.name}” làm mặc định."),
        )

    def open(self, item):
        def opened(document):
            if document.already_open:
                text = f"“{item.map.name}” đang mở sẵn trong AutoCAD."
            elif document.read_only:
                text = f"Đã mở “{item.map.name}” ở chế độ chỉ đọc."
            else:
                text = f"Đã mở “{item.map.name}” trong AutoCAD."
            self.message.emit(text)

        self._run(
            lambda: self.service.open(item.map.id),
            opened,
            start="Đang mở AutoCAD. Lần đầu có thể mất khoảng một phút…",
        )
