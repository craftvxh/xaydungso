"""Cài đặt: Dữ liệu (SQLite), Telegram Bot and Excel sections (Stitch design).

Persistence goes through the settings use case; status tiles are read-only
facts from ``SqliteDiagnostics``. No backup, repair or Excel import here.
"""

import time

from PyQt6.QtCore import QSize, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    LineEdit,
    PasswordLineEdit,
    PrimaryPushButton,
    PushButton,
    ScrollArea,
    SwitchButton,
)

from xaydungso.application.ports import NotificationError
from xaydungso.application.settings import Preferences
from xaydungso.domain.records import ValidationError
from xaydungso.presentation.components import (
    DotStatus,
    FeedbackLabel,
    PageHeader,
    icon_label,
)
from xaydungso.presentation.icons import Icon, colored_icon
from xaydungso.presentation.theme import (
    COLORS,
    NAV_ITEM_HEIGHT,
    PAGE_MARGINS,
    PAGE_SPACING,
    PANEL_GAP,
    SPACE,
    refresh_style,
    style_controls,
    styled,
)

SHEET = """
QWidget#settings { background: transparent; }
QLabel { background: transparent; color: @ink; font-size: @fs_body; }
QWidget#settingsBody, QScrollArea { background: transparent; border: none; }
QFrame#subNav, QFrame[role="panel"] { background: @surface;
    border: 1px solid @border; border-radius: @r_panel; }
QPushButton[role="navItem"] { background: transparent; border: none;
    border-radius: @r_control; text-align: left; }
QPushButton[role="navItem"]:hover { background: @hover; }
QPushButton[role="navItem"]:focus { border: 1px solid @accent; }
QPushButton[role="navItem"]:checked { background: @primary; }
QLabel[role="navTitle"] { font-size: @fs_body; font-weight: 600; }
QLabel[role="navTitle"][on="true"] {
    color: @on_primary; }
QLabel[role="sectionTitle"] { font-size: @fs_heading; font-weight: 600; }
QLabel[role="small"] { color: @text_secondary; font-size: @fs_small; }
QLabel[role="field"] { font-size: @fs_body; font-weight: 600; }
QFrame[role="tile"] { background: @table_header; border: 1px solid @border_subtle;
    border-radius: @r_inner; }
QLabel[role="tileLabel"] { color: @text_secondary; font-size: @fs_small; }
QLabel[role="tileValue"] { font-size: @fs_heading; font-weight: 600; }
QLabel[role="tileUnit"] { color: @text_secondary; font-size: @fs_small; }
QFrame[role="info"] { background: @table_header; border: 1px solid @border_subtle;
    border-radius: @r_inner; }
QLabel#settingsFeedback { color: @ink; font-size: @fs_body; }
"""


def _chip(status, text, tone=""):
    tones = {"ok": "success", "bad": "danger", "busy": "warning"}
    status.set(text.removeprefix("●").strip(), tones.get(tone, "neutral"))


def _note(tile, text):
    tile.note.setText(text)
    tile.note.setVisible(bool(text))


class SettingsPage(QWidget):
    SECTIONS = (
        ("data", Icon.LIBRARY, "Dữ liệu"),
        ("telegram", Icon.SEND, "Telegram"),
        ("excel", Icon.DOCUMENT, "Sổ Excel"),
        ("app", Icon.SETTING, "Ứng dụng"),
    )
    # Chạy nền switch, after it is saved: MainWindow follows it on X.
    close_to_tray_changed = pyqtSignal(bool)

    def __init__(
        self,
        service,
        runner,
        output_path,
        parent=None,
        diagnostics=None,
        export=None,
        startup=None,
    ):
        super().__init__(parent)
        self.setObjectName("settings")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        styled(self, SHEET)
        self.service, self.runner = service, runner
        self.output_path = output_path
        self.diagnostics, self.export = diagnostics, export
        self.startup = startup
        layout = QVBoxLayout(self)
        layout.setContentsMargins(*PAGE_MARGINS)
        layout.setSpacing(PAGE_SPACING)

        # No subtitle: the user dropped description lines here (02/12/2026).
        header = PageHeader("Cài đặt", Icon.SETTING, "", self)
        layout.addWidget(header)

        # One vertical scroll of grouped sections; the sub-nav jumps to them.
        body = QHBoxLayout()
        body.setSpacing(PANEL_GAP)
        body.addWidget(self._sub_nav(), 0, Qt.AlignmentFlag.AlignTop)
        content = QWidget(self)
        content.setObjectName("settingsBody")
        sections = QVBoxLayout(content)
        sections.setContentsMargins(0, 0, SPACE["s"], 0)  # Room for the scroll bar.
        sections.setSpacing(PANEL_GAP)
        self.sections = [
            self._data_section(),
            self._telegram_section(),
            self._excel_section(),
            self._app_section(),
        ]
        for section in self.sections:
            sections.addWidget(section)
        sections.addStretch()
        self.scroll = ScrollArea(self)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setWidget(content)
        self.scroll.verticalScrollBar().valueChanged.connect(self._follow_scroll)
        body.addWidget(self.scroll, 1)
        layout.addLayout(body, 1)
        self.feedback = FeedbackLabel(self)
        self.feedback.setObjectName("settingsFeedback")
        self.feedback.setWordWrap(True)
        layout.addWidget(self.feedback)
        style_controls(self)
        self._mark(0)
        self.load()

    # Layout -------------------------------------------------------------------------

    def _sub_nav(self):
        panel = QFrame(self)
        panel.setObjectName("subNav")
        panel.setFixedWidth(220)
        box = QVBoxLayout(panel)
        box.setContentsMargins(8, 12, 8, 12)
        box.setSpacing(4)
        self.nav_group = QButtonGroup(self)
        self.nav_buttons, self.nav_parts = [], []
        for index, (_, icon, title) in enumerate(self.SECTIONS):
            button = QPushButton(panel)
            button.setProperty("role", "navItem")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            row = QHBoxLayout(button)
            row.setContentsMargins(12, 0, 12, 0)
            row.setSpacing(12)
            mark = icon_label(icon, 16, button, COLORS["primary"])
            name = QLabel(title, button)
            name.setProperty("role", "navTitle")
            row.addWidget(mark)
            row.addWidget(name, 1)
            for widget in (mark, name):
                widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            button.setFixedHeight(NAV_ITEM_HEIGHT)
            self.nav_group.addButton(button, index)
            box.addWidget(button)
            self.nav_buttons.append(button)
            self.nav_parts.append((mark, icon, name))
        self.nav_group.idClicked.connect(self.show_section)
        return panel

    def _panel(self, title):
        panel = QFrame()
        panel.setProperty("role", "panel")
        box = QVBoxLayout(panel)
        box.setContentsMargins(SPACE["l"], SPACE["m"], SPACE["l"], SPACE["m"])
        box.setSpacing(SPACE["ms"])
        head = QHBoxLayout()
        name = QLabel(title, panel)
        name.setProperty("role", "sectionTitle")
        chip = DotStatus("", "neutral", panel)
        head.addWidget(name)
        head.addWidget(chip)
        head.addStretch()
        box.addLayout(head)
        return panel, box, chip

    @staticmethod
    def _tile(label, parent):
        tile = QFrame(parent)
        tile.setProperty("role", "tile")
        box = QVBoxLayout(tile)
        box.setContentsMargins(12, 10, 12, 10)
        box.setSpacing(2)
        caption = QLabel(label, tile)
        caption.setProperty("role", "tileLabel")
        line = QHBoxLayout()
        line.setSpacing(8)
        value = QLabel("—", tile)
        value.setProperty("role", "tileValue")
        unit = QLabel(tile)
        unit.setProperty("role", "tileUnit")
        line.addWidget(value)
        line.addWidget(unit, 0, Qt.AlignmentFlag.AlignBottom)
        line.addStretch()
        note = QLabel(tile)
        note.setProperty("role", "small")
        note.setWordWrap(True)
        note.hide()  # See _note.
        box.addWidget(caption)
        box.addLayout(line)
        box.addWidget(note)
        tile.value, tile.unit, tile.note = value, unit, note
        return tile

    @staticmethod
    def _field(text, parent):
        label = QLabel(
            text.replace(" *", f" <span style='color:{COLORS['danger']}'>*</span>"),
            parent,
        )
        label.setProperty("role", "field")
        return label

    def _data_section(self):
        panel, box, self.data_chip = self._panel("Dữ liệu")
        row = QHBoxLayout()
        self.database_path = LineEdit(panel)
        self.database_path.setReadOnly(True)
        path = str(self.service.directory / "xaydungso.sqlite3")
        self.database_path.setText(path)
        self.database_path.setToolTip(path)
        self.open_folder_button = PushButton(Icon.FOLDER, "Mở thư mục", panel)
        self.open_folder_button.clicked.connect(self.open_directory)
        row.addWidget(self.database_path, 1)
        row.addWidget(self.open_folder_button)
        box.addLayout(row)
        grid = QGridLayout()
        grid.setSpacing(SPACE["ms"])
        self.data_tiles = {}
        for index, (key, label) in enumerate(
            (
                ("connection", "Kết nối"),
                ("version", "SQLite"),
                ("size", "Dung lượng"),
                ("records", "Đã lưu"),
                ("schema", "Phiên bản dữ liệu"),
                ("integrity", "Toàn vẹn"),
            )
        ):
            tile = self._tile(label, panel)
            grid.addWidget(tile, index // 2, index % 2)
            self.data_tiles[key] = tile
        box.addLayout(grid)
        foot = QHBoxLayout()
        self.data_checked = QLabel(panel)
        self.data_checked.setProperty("role", "small")
        self.data_check_button = PushButton(Icon.SYNC, "Kiểm tra lại", panel)
        self.data_check_button.clicked.connect(self.refresh_status)
        foot.addWidget(self.data_checked)
        foot.addStretch()
        foot.addWidget(self.data_check_button)
        box.addLayout(foot)
        return panel

    def _telegram_section(self):
        panel, box, self.telegram_chip = self._panel("Telegram")
        tiles = QHBoxLayout()
        tiles.setSpacing(SPACE["ms"])
        self.telegram_tiles = {}
        for key, label in (
            ("latency", "Phản hồi"),
            ("sent", "Hôm nay"),
            ("chat", "Kênh nhận"),
        ):
            tile = self._tile(label, panel)
            tiles.addWidget(tile, 1)
            self.telegram_tiles[key] = tile
        box.addLayout(tiles)
        box.addWidget(self._field("Bot Token *", panel))
        self.token = PasswordLineEdit(panel)
        self.token.setPlaceholderText("Lấy từ @BotFather")
        box.addWidget(self.token)
        self.token.setToolTip("Lưu mã hóa theo tài khoản Windows")
        box.addWidget(self._field("Chat ID *", panel))
        chat_row = QHBoxLayout()
        chat_row.setSpacing(SPACE["s"])
        self.chat_id = LineEdit(panel)
        self.chat_id.setPlaceholderText("VD: 123456789 hoặc -1001234567890")
        self.chat_id.setToolTip("Mở chat với bot và bấm Start trước khi kiểm tra")
        # Reads the bot's recent messages with the token being typed.
        self.find_chat_button = PushButton(Icon.SCAN, "Lấy Chat ID", panel)
        self.find_chat_button.setToolTip(
            "Nhắn /start cho bot (hoặc nhắn trong nhóm có bot) rồi bấm để tự điền"
        )
        self.find_chat_button.setEnabled(False)
        self.find_chat_button.clicked.connect(self.find_chat)
        self.token.textChanged.connect(self._token_changed)
        chat_row.addWidget(self.chat_id, 1)
        chat_row.addWidget(self.find_chat_button)
        box.addLayout(chat_row)
        if self.startup is not None:
            box.addWidget(self._startup_row(panel))
        actions = QHBoxLayout()
        actions.addStretch()
        self.check_button = PushButton(Icon.SYNC, "Kiểm tra", panel)
        self.check_button.setToolTip("Kiểm tra cấu hình đang nhập, không gửi tin")
        self.check_button.clicked.connect(self.check_telegram)
        self.test_button = PushButton(Icon.SEND, "Gửi thử", panel)
        self.test_button.setToolTip("Gửi một tin bằng cấu hình đang nhập")
        self.test_button.clicked.connect(self.test_telegram)
        self.save_button = PrimaryPushButton(Icon.ACCEPT, "Lưu", panel)
        self.save_button.setEnabled(False)
        self.save_button.setToolTip(
            "Áp dụng cho lịch nhắc. Để trống cả hai ô để dùng biến môi trường."
        )
        self.save_button.clicked.connect(self.save)
        for button in (self.check_button, self.test_button, self.save_button):
            actions.addWidget(button)
        box.addLayout(actions)
        _chip(self.telegram_chip, "Chưa kiểm tra")
        return panel

    def _switch_row(self, title, hint, parent):
        """Info frame: one-line title and a Bật/Tắt switch; hint on hover."""
        frame = QFrame(parent)
        frame.setProperty("role", "info")
        frame.setToolTip(hint)
        row = QHBoxLayout(frame)
        row.setContentsMargins(12, 8, 12, 8)
        row.setSpacing(12)
        name = QLabel(title, frame)
        name.setProperty("role", "field")
        row.addWidget(name, 1)
        switch = SwitchButton(frame)
        switch.setOnText("Bật")
        switch.setOffText("Tắt")
        row.addWidget(switch, 0, Qt.AlignmentFlag.AlignVCenter)
        return frame, switch

    def _startup_row(self, parent):
        frame, self.startup_switch = self._switch_row(
            "Nhắc nền cùng Windows", "Tự chạy ẩn khi đăng nhập Windows", parent
        )
        self.startup_switch.setChecked(self.startup.enabled())
        self.startup_switch.checkedChanged.connect(self.set_startup)
        return frame

    def _app_section(self):
        panel, box, chip = self._panel("Ứng dụng")
        chip.hide()
        frame, self.tray_switch = self._switch_row(
            "Chạy nền khi đóng cửa sổ",
            "Bật: nút X ẩn xuống khay hệ thống. Tắt: nút X thoát hẳn.",
            panel,
        )
        self.tray_switch.setChecked(True)
        self.tray_switch.setEnabled(False)  # Until the settings are read.
        self.tray_switch.checkedChanged.connect(self.set_close_to_tray)
        box.addWidget(frame)
        return panel

    def set_close_to_tray(self, value):
        self.tray_switch.setEnabled(False)

        def done(saved):
            self._show_tray(saved.close_to_tray)
            self.close_to_tray_changed.emit(saved.close_to_tray)
            self.feedback.setText(
                "Đã bật chạy nền: nút X ẩn ứng dụng xuống khay hệ thống."
                if saved.close_to_tray
                else "Đã tắt chạy nền: nút X thoát hẳn ứng dụng."
            )

        def failed(error):
            self._show_tray(not value)  # Nothing was saved.
            self.show_error(error)

        self.runner.submit(lambda: self.service.set_close_to_tray(value), done, failed)

    def _show_tray(self, value):
        self.tray_switch.blockSignals(True)
        self.tray_switch.setChecked(value)
        self.tray_switch.blockSignals(False)
        self.tray_switch.setEnabled(True)

    def set_startup(self, value):
        try:
            self.startup.set_enabled(value)
        except RuntimeError as error:
            self.feedback.setText(str(error))
        else:
            self.feedback.setText(
                "Đã bật nhắc nền cùng Windows."
                if value
                else "Đã tắt nhắc nền cùng Windows."
            )
        self._sync_startup()

    def _sync_startup(self):
        self.startup_switch.blockSignals(True)
        self.startup_switch.setChecked(self.startup.enabled())
        self.startup_switch.blockSignals(False)

    def _excel_section(self):
        panel, box, self.excel_chip = self._panel("Sổ Excel")
        row = QHBoxLayout()
        self.excel_file = LineEdit(panel)
        self.excel_file.setPlaceholderText("Chọn file .xlsx có sẵn")
        self.excel_file.setToolTip(
            "Giữ dòng có sẵn, thêm/sửa theo mã hồ sơ. Đổi file cần mở lại phần mềm"
        )
        browse = PushButton(Icon.FOLDER, "Chọn file", panel)
        browse.setToolTip("File .xlsx có sẵn theo mẫu 14 cột A–N")
        browse.clicked.connect(self.choose_file)
        row.addWidget(self.excel_file, 1)
        row.addWidget(browse)
        box.addLayout(row)
        tiles = QHBoxLayout()
        tiles.setSpacing(SPACE["ms"])
        self.excel_tiles = {}
        for key, label in (
            ("auto", "Tự động ghi"),
            ("modified", "Ghi gần nhất"),
            ("written", "Đã ghi"),
        ):
            tile = self._tile(label, panel)
            tiles.addWidget(tile, 1)
            self.excel_tiles[key] = tile
        box.addLayout(tiles)
        actions = QHBoxLayout()
        actions.addStretch()
        self.open_excel_button = PushButton(Icon.DOCUMENT, "Mở file", panel)
        self.open_excel_button.clicked.connect(self.open_excel)
        self.export_button = PushButton(Icon.SYNC, "Ghi lại ngay", panel)
        self.export_button.setToolTip("Ghi lại toàn bộ hồ sơ vào file Excel đang dùng")
        self.export_button.clicked.connect(self.export_now)
        self.export_button.setVisible(self.export is not None)
        self.excel_save_button = PrimaryPushButton(Icon.ACCEPT, "Lưu", panel)
        self.excel_save_button.clicked.connect(self.save)
        for button in (
            self.open_excel_button,
            self.export_button,
            self.excel_save_button,
        ):
            actions.addWidget(button)
        box.addLayout(actions)
        return panel

    # Navigation and status ----------------------------------------------------------

    def show_section(self, index):
        """Scroll the section to the top of the view (sub-nav click)."""
        self.scroll.verticalScrollBar().setValue(self.sections[index].y())
        self._mark(index)
        self.feedback.setText("")  # Messages belong to the section that made them.

    def current_section(self):
        return self.nav_group.checkedId()

    def _follow_scroll(self, value):
        # Last section whose top is at (or above) the top of the view; at the
        # bottom of the scroll the last section, which may never reach the top.
        bar = self.scroll.verticalScrollBar()
        index = 0
        for number, section in enumerate(self.sections):
            if section.y() <= value + SPACE["m"]:
                index = number
        if bar.maximum() and value >= bar.maximum():
            index = len(self.sections) - 1
        if index != self.current_section():
            self._mark(index)

    def _mark(self, index):
        self.nav_buttons[index].setChecked(True)
        for number, (mark, icon, name) in enumerate(self.nav_parts):
            on = number == index
            color = COLORS["on_primary" if on else "primary"]
            mark.setPixmap(colored_icon(icon, color).pixmap(QSize(16, 16)))
            refresh_style(name, on=on)

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh_status()
        if self.startup is not None:
            self._sync_startup()  # The shortcut may change outside the app.

    def refresh_status(self):
        if self.diagnostics is None:
            _chip(self.data_chip, "Không có thông tin")
            return
        _chip(self.data_chip, "Đang kiểm tra…", "busy")
        workbook = self.output_path

        def load():
            return (
                self.diagnostics.database_status(),
                self.diagnostics.telegram_sent_today(),
                self.diagnostics.excel_status(workbook),
            )

        self.runner.submit(load, self._status, self._status_failed)

    def _status(self, loaded):
        database, sent_today, excel = loaded
        ok = database.integrity == "ok"
        _chip(
            self.data_chip,
            "●  Bình thường" if ok else "●  Có lỗi toàn vẹn",
            "ok" if ok else "bad",
        )
        values = {
            "connection": ("Tốt", "", ""),
            "version": (
                f"v{database.sqlite_version}",
                "",
                "",
            ),
            "size": (f"{database.size_bytes / 1_048_576:.2f}", "MB", ""),
            "records": (str(database.records), "hồ sơ", ""),
            "schema": (f"v{database.schema_version}", "", ""),
            "integrity": (
                "OK" if ok else "Lỗi",
                "",
                "" if ok else database.integrity[:120],
            ),
        }
        for key, (value, unit, note) in values.items():
            tile = self.data_tiles[key]
            tile.value.setText(value)
            tile.unit.setText(unit)
            _note(tile, note)
        self.data_checked.setText(f"Kiểm tra lúc {database.checked_at:%H:%M:%S}")
        sent = self.telegram_tiles["sent"]
        sent.value.setText(str(sent_today))
        sent.unit.setText("tin")
        auto = self.excel_tiles["auto"]
        auto.value.setText("Bật")
        auto.setToolTip("Ghi khi lưu hoặc xóa hồ sơ")
        modified = self.excel_tiles["modified"]
        written = self.excel_tiles["written"]
        if excel.exists:
            _chip(self.excel_chip, "●  Đang dùng", "ok")
            modified.value.setText(f"{excel.modified_at:%d/%m/%Y}")
            modified.unit.setText(f"{excel.modified_at:%H:%M}")
            _note(modified, "")
            written.value.setText(str(excel.written_records))
            written.unit.setText("hồ sơ")
        else:
            _chip(self.excel_chip, "●  Không thấy file", "bad")
            for tile in (modified, written):
                tile.value.setText("—")
                tile.unit.setText("")
            _note(modified, "Chọn file rồi Lưu")

    def _status_failed(self, _error):
        _chip(self.data_chip, "●  Không đọc được", "bad")
        self.data_checked.setText("Kiểm tra quyền truy cập thư mục dữ liệu.")

    # Actions (behaviour unchanged from the previous page) -------------------------

    def show_error(self, error):
        self.feedback.setText(
            str(error)
            if isinstance(error, (ValidationError, NotificationError))
            else "Không thể thực hiện. Vui lòng kiểm tra file/quyền truy cập và thử lại."
        )

    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Chọn file Excel có sẵn", self.excel_file.text(), "Excel (*.xlsx)"
        )
        if path:
            self.excel_file.setText(path)

    def open_directory(self):
        if not QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(self.service.directory))
        ):
            self.feedback.setText("Không mở được thư mục dữ liệu.")

    def open_excel(self):
        path = self.excel_file.text().strip()
        if not path:
            self.feedback.setText("Chưa chọn file Excel.")
        elif not QDesktopServices.openUrl(QUrl.fromLocalFile(path)):
            self.feedback.setText(f"Không mở được file Excel. File ở: {path}")

    def export_now(self):
        self.export_button.setEnabled(False)
        self.feedback.setText("Đang ghi lại file Excel…")

        def done(error):
            self.export_button.setEnabled(True)
            self.feedback.setText(error or "Đã ghi lại toàn bộ hồ sơ vào file Excel.")
            self.refresh_status()

        def failed(error):
            self.export_button.setEnabled(True)
            self.show_error(error)

        self.runner.submit(self.export, done, failed)

    def load(self):
        self.save_button.setEnabled(False)
        self.runner.submit(self.service.load, self.loaded, self.show_error)

    def loaded(self, value):
        self.token.setText(value.telegram_token)
        self.chat_id.setText(value.telegram_chat_id)
        self.excel_file.setText(str(self.service.export_path(value)))
        self._show_tray(value.close_to_tray)
        self.feedback.setText("")
        self.save_button.setEnabled(True)

    def save(self):
        value = Preferences(
            self.excel_file.text(),
            self.token.text(),
            self.chat_id.text(),
            "merge",
            self.tray_switch.isChecked(),
        )
        self.save_button.setEnabled(False)
        self.excel_save_button.setEnabled(False)
        self.runner.submit(lambda: self.service.save(value), self.saved, self.failed)

    def saved(self, _):
        self.save_button.setEnabled(True)
        self.excel_save_button.setEnabled(True)
        self.feedback.setText(
            "Đã lưu. Telegram áp dụng từ lần gửi sau; đổi file Excel cần mở lại phần mềm."
        )

    def failed(self, error):
        self.save_button.setEnabled(True)
        self.excel_save_button.setEnabled(True)
        self.show_error(error)

    def _token_changed(self, text):
        self.find_chat_button.setEnabled(bool(text.strip()))

    def find_chat(self):
        token = self.token.text()
        self.find_chat_button.setEnabled(False)
        self.feedback.setText("Đang tìm Chat ID…")

        def success(result):
            chat_id, name = result
            self._token_changed(self.token.text())
            self.chat_id.setText(chat_id)
            self.telegram_tiles["chat"].value.setText(name)
            self.feedback.setText(
                f"Đã điền Chat ID của “{name}”. Bấm Kiểm tra rồi Lưu để dùng."
            )

        def failure(error):
            self._token_changed(self.token.text())
            self.show_error(error)

        self.runner.submit(
            lambda: self.service.find_telegram_chat(token), success, failure
        )

    def check_telegram(self):
        self._telegram_action(False)

    def test_telegram(self):
        self._telegram_action(True)

    def _telegram_action(self, send):
        token, chat = self.token.text(), self.chat_id.text()
        self.check_button.setEnabled(False)
        self.test_button.setEnabled(False)
        _chip(self.telegram_chip, "●  Đang kết nối…", "busy")
        self.feedback.setText("Đang gửi thử…" if send else "Đang kiểm tra…")
        started = time.perf_counter()

        def success(result):
            self.check_button.setEnabled(True)
            self.test_button.setEnabled(True)
            message, name = result if isinstance(result, tuple) else (result, None)
            elapsed = round((time.perf_counter() - started) * 1000)
            _chip(self.telegram_chip, "●  Đã kết nối", "ok")
            latency = self.telegram_tiles["latency"]
            latency.value.setText(str(elapsed))
            latency.unit.setText("ms")
            if name:
                chat = self.telegram_tiles["chat"]
                chat.value.setText(name)
            self.feedback.setText(message)
            if send:
                self.refresh_status()

        def failure(error):
            self.check_button.setEnabled(True)
            self.test_button.setEnabled(True)
            _chip(self.telegram_chip, "●  Lỗi kết nối", "bad")
            self.show_error(error)

        action = self.service.test_telegram if send else self.service.check_telegram
        self.runner.submit(lambda: action(token, chat), success, failure)
