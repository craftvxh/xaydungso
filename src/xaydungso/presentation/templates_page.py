"""Nhắc nhở > Cấu hình: manage notification templates (Stitch "Cấu hình" export)."""

from datetime import UTC, datetime

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    CheckBox,
    LineEdit,
    PlainTextEdit,
    PrimaryPushButton,
    PushButton,
    ScrollArea,
    SearchLineEdit,
    TransparentPushButton,
    TransparentToolButton,
)

from xaydungso.domain.records import ValidationError
from xaydungso.domain.reminders import LOCAL_ZONE
from xaydungso.domain.templates import VARIABLES, Template
from xaydungso.presentation.components import DotStatus, PageHeader, icon_label
from xaydungso.presentation.confirm import ConfirmBox
from xaydungso.presentation.icons import Icon
from xaydungso.presentation.record_widgets import compact_checkbox
from xaydungso.presentation.theme import (
    COLORS,
    PAGE_MARGINS,
    PAGE_SPACING,
    PANEL_GAP,
    style_button,
    style_controls,
    styled,
)

EMOJI = ("🔔", "📁", "👤", "📅", "⚠️", "✅", "❗")
DIVIDER = "────────────"

SHEET = """
QWidget#templates { background: transparent; }
QLabel { background: transparent; color: @ink; font-size: @fs_body; }
QLabel[role="muted"] { color: @text_secondary; font-size: @fs_small; }
QLabel[role="small"] { color: @text_secondary; font-size: @fs_small; }
QLabel[role="panelTitle"] { font-size: @fs_heading; font-weight: 600; }
QLabel[role="field"] { font-size: @fs_body; font-weight: 600; }
QLabel[role="chip"] { background: @sidebar; color: @primary;
    border-radius: @r_inner; padding: 1px 8px; font-size: @fs_tiny; font-weight: 600; }
QFrame[role="panel"] { background: @surface; border: 1px solid @border;
    border-radius: @r_panel; }
QWidget#tplList, QScrollArea { background: transparent; border: none; }
QPushButton[role="tplCard"] { background: transparent; border: none;
    border-radius: @r_inner; text-align: left; }
QPushButton[role="tplCard"]:hover { background: @table_header; }
QPushButton[role="tplCard"]:checked { background: @selected; }
QPushButton[role="tplCard"]:focus { border: 1px solid @accent; }
QLabel[role="cardName"] { font-size: @fs_body; font-weight: 600; }
QLabel[role="defaultChip"] { background: transparent; color: @text_secondary;
    border: 1px solid @text_secondary; border-radius: @r_inner; padding: 0 6px;
    font-size: @fs_tiny; font-weight: 500; }
QFrame#toolbarBox { background: @table_header; border: 1px solid @border_subtle;
    border-radius: @r_inner; }
QFrame#varBox { background: @table_header; border: 1px solid @border_subtle;
    border-radius: @r_inner; }
QFrame#previewFrame { background: @table_header; border: 1px solid @border_subtle;
    border-radius: @r_inner; }
QFrame#bubble { background: @surface; border: 1px solid @border_subtle;
    border-radius: @r_inner; }
QLabel#bubbleHead { font-size: @fs_body; font-weight: 700; }
QLabel#botChip { background: @info_surface; color: @info; border-radius: @r_small;
    padding: 0 5px; font-size: @fs_tiny; font-weight: 700; }
QLabel#previewText { font-size: @fs_body; }
QFrame#tplFooter { background: @surface; border: none;
    border-top: 1px solid @border_subtle; border-bottom-left-radius: @r_panel_in;
    border-bottom-right-radius: @r_panel_in; }
QLabel#tplError { color: @danger; font-size: @fs_small; }
QPushButton[role="segment"] { background: transparent; border: 1px solid transparent;
    border-radius: @r_control; padding: 4px 10px; font-size: @fs_small; color: @text_secondary; }
QPushButton[role="segment"]:hover { background: @hover; }
QPushButton[role="segment"]:focus { border-color: @accent; }
QPushButton[role="segment"]:checked { background: @primary; color: @on_primary;
    font-weight: 600; }
QFrame#segmentBox { background: @table_header; border: 1px solid @border_subtle;
    border-radius: @r_inner; }
"""


def ago(timestamp):
    """'10 phút trước' style label for the template list."""
    if not timestamp:
        return ""
    try:
        moment = datetime.fromisoformat(timestamp)
    except ValueError:
        return ""
    seconds = (datetime.now(UTC) - moment).total_seconds()
    if seconds < 60:
        return "Vừa xong"
    if seconds < 3600:
        return f"{int(seconds // 60)} phút trước"
    if seconds < 86400:
        return f"{int(seconds // 3600)} giờ trước"
    if seconds < 7 * 86400:
        return f"{int(seconds // 86400)} ngày trước"
    return moment.astimezone(LOCAL_ZONE).strftime("%d/%m/%Y")


class TemplatesPage(QWidget):
    back = pyqtSignal()
    changed = pyqtSignal()

    def __init__(self, service, runner, parent=None):
        super().__init__(parent)
        self.setObjectName("templates")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        styled(self, SHEET)
        self.service, self.runner = service, runner
        self.templates, self.cards = [], []
        self.current = None  # Template being edited (id None = new, unsaved).
        self.loading_editor = False
        self.dirty = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(*PAGE_MARGINS)
        layout.setSpacing(PAGE_SPACING)

        # Header.
        self.back_button = TransparentPushButton("←  Quay lại Nhắc nhở", self)
        style_button(self.back_button, "tertiary", compact=True)
        layout.addWidget(self.back_button, 0, Qt.AlignmentFlag.AlignLeft)
        header = PageHeader(
            "Cấu hình nội dung thông báo",
            Icon.SETTING,
            "Tạo và quản lý các mẫu nội dung dùng cho lịch nhắc",
            self,
        )
        self.add_button = PrimaryPushButton(Icon.ADD, "Thêm mẫu", self)
        header.add_actions(self.add_button)
        layout.addWidget(header)

        body = QHBoxLayout()
        body.setSpacing(PANEL_GAP)
        body.addWidget(self._list_panel())
        body.addWidget(self._editor_panel(), 1)
        layout.addLayout(body, 1)

        style_controls(self)
        self.back_button.clicked.connect(self._back)
        self.add_button.clicked.connect(self._new)
        self.search.textChanged.connect(lambda _: self._show_list())
        self.reload_button.clicked.connect(
            lambda: self.refresh() if self._confirm_discard() else None
        )
        self.name.textChanged.connect(self._edited)
        self.body.textChanged.connect(self._edited)
        self.default_check.stateChanged.connect(self._edited)
        self.save_button.clicked.connect(self._save)
        self.revert_button.clicked.connect(self._revert)
        self.delete_button.clicked.connect(self._delete)
        self.refresh()

    # Layout -------------------------------------------------------------------------

    def _list_panel(self):
        panel = QFrame(self)
        panel.setProperty("role", "panel")
        panel.setFixedWidth(320)
        box = QVBoxLayout(panel)
        box.setContentsMargins(12, 12, 12, 12)
        box.setSpacing(8)
        head = QHBoxLayout()
        title = QLabel("Mẫu thông báo", panel)
        title.setProperty("role", "panelTitle")
        self.count = QLabel(panel)
        self.count.setProperty("role", "chip")
        self.reload_button = TransparentToolButton(Icon.SYNC, panel)
        self.reload_button.setToolTip("Tải lại")
        head.addWidget(title)
        head.addWidget(self.count, 0, Qt.AlignmentFlag.AlignVCenter)
        head.addStretch()
        head.addWidget(self.reload_button)
        box.addLayout(head)
        self.search = SearchLineEdit(panel)
        self.search.setPlaceholderText("Tìm mẫu thông báo...")
        box.addWidget(self.search)
        scroll = ScrollArea(panel)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        holder = QWidget()
        holder.setObjectName("tplList")
        self.list_layout = QVBoxLayout(holder)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(4)
        self.list_layout.addStretch()
        scroll.setWidget(holder)
        box.addWidget(scroll, 1)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        return panel

    def _editor_panel(self):
        panel = QFrame(self)
        panel.setProperty("role", "panel")
        outer = QVBoxLayout(panel)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        scroll = ScrollArea(panel)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        holder = QWidget()
        holder.setObjectName("tplList")
        box = QVBoxLayout(holder)
        box.setContentsMargins(20, 14, 20, 14)
        box.setSpacing(8)
        scroll.setWidget(holder)
        outer.addWidget(scroll, 1)

        head = QHBoxLayout()
        head.setSpacing(8)
        head.addWidget(icon_label(Icon.EDIT, 16, panel, COLORS["primary"]))
        title = QLabel("Chỉnh sửa mẫu thông báo", panel)
        title.setProperty("role", "panelTitle")
        self.saved = DotStatus("", "neutral", panel)
        head.addWidget(title)
        head.addStretch()
        head.addWidget(self.saved)
        box.addLayout(head)

        box.addWidget(self._field("Tên mẫu thông báo *"))
        self.name = LineEdit(panel)
        self.name.setPlaceholderText("VD: Nhắc hồ sơ sắp đến hạn")
        box.addWidget(self.name)

        label_row = QHBoxLayout()
        label_row.addWidget(self._field("Nội dung thông báo *"))
        label_row.addStretch()
        plain = QLabel(
            "Văn bản thường, nhiều dòng; hiển thị giống nhau trên Telegram và Windows"
        )
        plain.setProperty("role", "small")
        label_row.addWidget(plain)
        box.addLayout(label_row)
        toolbar = QFrame(panel)
        toolbar.setObjectName("toolbarBox")
        tools = QHBoxLayout(toolbar)
        tools.setContentsMargins(6, 4, 6, 4)
        tools.setSpacing(6)
        bullet = TransparentPushButton("•  Gạch đầu dòng", toolbar)
        bullet.setToolTip("Thêm dấu • ở đầu dòng đang chọn")
        bullet.clicked.connect(self._bullet)
        divider = TransparentPushButton("—  Đường kẻ", toolbar)
        divider.setToolTip("Chèn một dòng kẻ ngang")
        divider.clicked.connect(lambda: self._insert_line(DIVIDER))
        tools.addWidget(bullet)
        tools.addWidget(divider)
        tools.addSpacing(8)
        for emoji in EMOJI:
            button = TransparentPushButton(emoji, toolbar)
            style_button(button, "tertiary", compact=True)
            button.setFixedWidth(34)
            button.setToolTip("Chèn biểu tượng")
            button.clicked.connect(lambda _, e=emoji: self._insert(e))
            tools.addWidget(button)
        tools.addStretch()
        box.addWidget(toolbar)
        self.body = PlainTextEdit(panel)
        self.body.setMinimumHeight(150)
        self.body.setPlaceholderText(
            "VD:\n🔔 THÔNG BÁO HỒ SƠ SẮP ĐẾN HẠN\n📁 Mã hồ sơ: {{ma_ho_so}}"
        )
        box.addWidget(self.body)

        variables = QFrame(panel)
        variables.setObjectName("varBox")
        var_box = QVBoxLayout(variables)
        var_box.setContentsMargins(10, 8, 10, 10)
        var_box.setSpacing(8)
        var_head = QHBoxLayout()
        var_title = QLabel("Chèn thông tin hồ sơ", variables)
        var_title.setProperty("role", "field")
        hint = QLabel("(Nhấp để chèn biến vào vị trí con trỏ)", variables)
        hint.setProperty("role", "small")
        var_count = QLabel(f"{len(VARIABLES)} biến khả dụng", variables)
        var_count.setProperty("role", "chip")
        var_head.addWidget(var_title)
        var_head.addWidget(hint)
        var_head.addStretch()
        var_head.addWidget(var_count)
        var_box.addLayout(var_head)
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.variable_buttons = {}
        for key, label in VARIABLES:
            button = PushButton(f"+  {label}   {{{{{key}}}}}", variables)
            button.clicked.connect(lambda _, k=key: self._insert(f"{{{{{k}}}}}"))
            buttons.addWidget(button)
            self.variable_buttons[key] = button
        buttons.addStretch()
        var_box.addLayout(buttons)
        box.addWidget(variables)

        self.default_check = compact_checkbox(CheckBox("Đặt làm mẫu mặc định", panel))
        default_hint = QLabel(
            "Mẫu này sẽ được tự động chọn khi tạo lịch nhắc mới.", panel
        )
        default_hint.setProperty("role", "small")
        box.addWidget(self.default_check)
        box.addWidget(default_hint)

        preview_head = QHBoxLayout()
        preview_head.setSpacing(8)
        preview_head.addWidget(icon_label(Icon.VIEW, 16, panel, COLORS["ink"]))
        preview_title = QLabel("Xem trước thông báo", panel)
        preview_title.setProperty("role", "panelTitle")
        preview_head.addWidget(preview_title)
        preview_head.addStretch()
        mode = QLabel("Chế độ hiển thị:", panel)
        mode.setProperty("role", "small")
        preview_head.addWidget(mode)
        segments = QFrame(panel)
        segments.setObjectName("segmentBox")
        seg = QHBoxLayout(segments)
        seg.setContentsMargins(3, 3, 3, 3)
        seg.setSpacing(3)
        self.preview_group = QButtonGroup(self)
        self.telegram_mode = self._segment("Telegram", segments)
        self.windows_mode = self._segment("Windows Toast", segments)
        self.telegram_mode.setChecked(True)
        for button in (self.telegram_mode, self.windows_mode):
            self.preview_group.addButton(button)
            seg.addWidget(button)
            button.toggled.connect(lambda _: self._preview())
        preview_head.addWidget(segments)
        box.addLayout(preview_head)

        frame = QFrame(panel)
        frame.setObjectName("previewFrame")
        frame_box = QVBoxLayout(frame)
        frame_box.setContentsMargins(12, 10, 12, 12)
        bubble = QFrame(frame)
        bubble.setObjectName("bubble")
        bubble_box = QVBoxLayout(bubble)
        bubble_box.setContentsMargins(12, 10, 12, 12)
        bubble_box.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(8)
        self.preview_icon = icon_label(Icon.SEND, 14, bubble, COLORS["primary"])
        self.preview_sender = QLabel(bubble)
        self.preview_sender.setObjectName("bubbleHead")
        self.bot_chip = QLabel("BOT", bubble)
        self.bot_chip.setObjectName("botChip")
        self.preview_time = QLabel(bubble)
        self.preview_time.setProperty("role", "small")
        top.addWidget(self.preview_icon)
        top.addWidget(self.preview_sender)
        top.addWidget(self.bot_chip)
        top.addStretch()
        top.addWidget(self.preview_time)
        self.preview_text = QLabel(bubble)
        self.preview_text.setObjectName("previewText")
        self.preview_text.setWordWrap(True)
        self.preview_text.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        sample = QLabel(
            "Khi tạo lịch, các biến {{...}} được thay bằng thông tin hồ sơ thật.",
            bubble,
        )
        sample.setProperty("role", "small")
        bubble_box.addLayout(top)
        bubble_box.addWidget(self.preview_text)
        frame_box.addWidget(bubble)
        frame_box.addWidget(sample)
        box.addWidget(frame)
        box.addStretch()

        footer = QFrame(panel)
        footer.setObjectName("tplFooter")
        foot = QHBoxLayout(footer)
        foot.setContentsMargins(16, 10, 16, 10)
        foot.setSpacing(12)
        self.delete_button = TransparentPushButton(Icon.DELETE, "Xóa mẫu", footer)
        style_button(self.delete_button, "soft")
        self.error = QLabel(footer)
        self.error.setObjectName("tplError")
        self.feedback = self.error  # Where MainWindow says why it cannot close.
        self.error.setWordWrap(True)
        self.revert_button = PushButton("Hủy thay đổi", footer)
        self.save_button = PrimaryPushButton(Icon.ACCEPT, "Lưu mẫu", footer)
        foot.addWidget(self.delete_button)
        foot.addWidget(self.error, 1)
        foot.addWidget(self.revert_button)
        foot.addWidget(self.save_button)
        outer.addWidget(footer)
        return panel

    @staticmethod
    def _field(text):
        label = QLabel(
            text.replace(" *", f" <span style='color:{COLORS['danger']}'>*</span>")
        )
        label.setProperty("role", "field")
        return label

    @staticmethod
    def _segment(text, parent):
        button = QPushButton(text, parent)
        button.setProperty("role", "segment")
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        return button

    # Data -------------------------------------------------------------------------

    def refresh(self, select_id=None):
        keep = (
            select_id
            if select_id is not None
            else (self.current.id if self.current else None)
        )
        self.runner.submit(
            self.service.list, lambda items: self._loaded(items, keep), self._failed
        )

    def _loaded(self, items, keep):
        self.templates = items
        self._show_list()
        target = next((t for t in items if t.id == keep), None)
        if target is None and items:
            target = items[0]
        if self.current is None or self.current.id is not None or keep is not None:
            self._edit(target)

    def _failed(self, error):
        self.error.setText(
            str(error)
            if isinstance(error, ValidationError)
            else "Không thực hiện được. Hãy thử lại."
        )

    def _show_list(self):
        for card in self.cards:
            self.group.removeButton(card)
            card.deleteLater()
        self.cards = []
        needle = self.search.text().strip().casefold()
        shown = [
            t
            for t in self.templates
            if not needle or needle in t.name.casefold() or needle in t.body.casefold()
        ]
        self.count.setText(f"{len(self.templates)} mẫu")
        for index, template in enumerate(shown):
            card = self._card(template)
            self.list_layout.insertWidget(index, card)
            self.cards.append(card)
        self._mark_selected()

    def _card(self, template):
        card = QPushButton()
        card.setProperty("role", "tplCard")
        card.setCheckable(True)
        card.setCursor(Qt.CursorShape.PointingHandCursor)
        card.template_id = template.id
        box = QVBoxLayout(card)
        box.setContentsMargins(10, 8, 10, 8)
        box.setSpacing(3)
        top = QHBoxLayout()
        name = QLabel(template.name, card)
        name.setProperty("role", "cardName")
        top.addWidget(name, 1)
        if template.is_default:
            chip = QLabel("Mặc định", card)
            chip.setProperty("role", "defaultChip")
            top.addWidget(chip, 0, Qt.AlignmentFlag.AlignVCenter)
        edit = TransparentToolButton(Icon.EDIT, card)
        style_button(edit, "tertiary", compact=True)
        edit.setIconSize(QSize(14, 14))
        edit.setFixedSize(28, 28)
        edit.setToolTip("Sửa mẫu")
        edit.clicked.connect(lambda _, t=template: self._edit_card(t))
        card.edit_button = edit
        top.addWidget(edit, 0, Qt.AlignmentFlag.AlignVCenter)
        first = next((line for line in template.body.splitlines() if line.strip()), "")
        preview = QLabel(first, card)
        preview.setProperty("role", "muted")
        preview.setMaximumWidth(276)
        when = QLabel(f"🕑  {ago(template.updated_at)}", card)
        when.setProperty("role", "small")
        box.addLayout(top)
        box.addWidget(preview)
        box.addWidget(when)
        for widget in (name, preview, when):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        card.setMinimumHeight(box.sizeHint().height())
        self.group.addButton(card)
        card.clicked.connect(lambda _, t=template: self._choose(t))
        return card

    def _mark_selected(self):
        current = self.current.id if self.current else None
        for card in self.cards:
            card.setChecked(card.template_id == current and current is not None)

    # Editing ------------------------------------------------------------------------

    def _choose(self, template):
        if self.current is not None and template.id == self.current.id:
            return
        if self._confirm_discard():
            self._edit(template)
        else:
            self._mark_selected()

    def _edit_card(self, template):
        """Sửa button: open the template in the editor and focus its name."""
        self._choose(template)
        if self.current is not None and self.current.id == template.id:
            self.name.setFocus()
            self.name.selectAll()

    def _confirm_discard(self):
        if not self.dirty:
            return True
        box = ConfirmBox(
            "Bỏ thay đổi chưa lưu?",
            "Mẫu đang sửa có thay đổi chưa lưu. Chuyển sang mẫu khác sẽ bỏ các thay đổi này.",
            self.window(),
        )
        box.yesButton.setText("Bỏ thay đổi")
        box.cancelButton.setText("Tiếp tục sửa")
        return bool(box.exec())

    def _edit(self, template):
        self.current = template
        self.loading_editor = True
        self.name.setText(template.name if template else "")
        self.body.setPlainText(template.body if template else "")
        self.default_check.setChecked(bool(template and template.is_default))
        self.loading_editor = False
        self.error.setText("")
        self._set_dirty(False)
        self.delete_button.setEnabled(bool(template and template.id is not None))
        self._mark_selected()
        self._preview()

    def _new(self):
        if self._confirm_discard():
            self.current = None
            self._edit(None)
            self.name.setText("Mẫu mới")
            self.name.selectAll()
            self.name.setFocus()
            self._set_dirty(True)

    def _revert(self):
        if self.current is None or self.current.id is None:
            self._edit(self.templates[0] if self.templates else None)
        else:
            self._edit(self.current)

    def _edited(self, *_):
        if not self.loading_editor:
            self._set_dirty(True)
            self._preview()

    def _set_dirty(self, dirty):
        self.dirty = dirty
        self.saved.set(
            "Có thay đổi chưa lưu" if dirty else "Đã lưu",
            "warning" if dirty else "success",
        )
        self.save_button.setEnabled(dirty)
        self.revert_button.setEnabled(dirty)

    def _insert(self, text):
        self.body.insertPlainText(text)
        self.body.setFocus()

    def _insert_line(self, text):
        cursor = self.body.textCursor()
        if cursor.positionInBlock():
            cursor.insertText("\n")
        cursor.insertText(text + "\n")
        self.body.setTextCursor(cursor)
        self.body.setFocus()

    def _bullet(self):
        cursor = self.body.textCursor()
        cursor.movePosition(cursor.MoveOperation.StartOfBlock)
        cursor.insertText("• ")
        self.body.setFocus()

    def _preview(self):
        # Exactly the editor text (user request 15/12/2026): variables stay as
        # {{...}}; no sample values, heading or deadline line are added.
        text = self.body.toPlainText() or "(Chưa có nội dung)"
        telegram = self.telegram_mode.isChecked()
        self.bot_chip.setVisible(telegram)
        self.preview_sender.setText("Xây Dựng Số Bot" if telegram else "Xây Dựng Số")
        self.preview_time.setText(
            f"Hôm nay {datetime.now(LOCAL_ZONE):%H:%M}" if telegram else "Bây giờ"
        )
        # pre-wrap keeps the editor's spaces and line breaks as typed.
        self.preview_text.setText(
            f'<div style="white-space: pre-wrap">{_escape(text)}</div>'
        )

    def _save(self):
        try:
            template = Template(
                self.current.id if self.current else None,
                self.name.text(),
                self.body.toPlainText().rstrip(),
                self.default_check.isChecked(),
            )
        except ValidationError as error:
            self.error.setText(str(error))
            return
        self.save_button.setEnabled(False)

        def saved(result):
            self.current = result
            self._set_dirty(False)
            self.refresh(result.id)
            self.changed.emit()

        def failed(error):
            self.save_button.setEnabled(True)
            self._failed(error)

        self.runner.submit(lambda: self.service.save(template), saved, failed)

    def _delete(self):
        if self.current is None or self.current.id is None:
            return
        if self.current.is_default:
            self.error.setText(
                "Không xóa được mẫu mặc định. Hãy đặt mẫu khác làm mặc định trước."
            )
            return
        box = ConfirmBox(
            "Xóa mẫu thông báo?",
            f'Mẫu "{self.current.name}" sẽ bị xóa vĩnh viễn. Các lịch nhắc đã tạo '
            "không bị ảnh hưởng.",
            self.window(),
        )
        box.yesButton.setText("Xóa mẫu")
        box.cancelButton.setText("Giữ mẫu")
        if box.exec():
            template_id = self.current.id
            self.current = None
            self.runner.submit(
                lambda: self.service.delete(template_id),
                lambda _: (self.refresh(), self.changed.emit()),
                self._failed,
            )

    def _back(self):
        if self._confirm_discard():
            self._set_dirty(False)
            if self.current is not None and self.current.id is None:
                self.current = None
            self.back.emit()


def _escape(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
