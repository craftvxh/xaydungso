"""Display-only widgets for the records page: status filter, badge and detail pane."""

from datetime import datetime

from PyQt6.QtCore import QEvent, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor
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
    ScrollArea,
    setCustomStyleSheet,
)

from xaydungso.domain.records import RecordStatus
from xaydungso.domain.reminders import LOCAL_ZONE
from xaydungso.presentation.components import OutlineChip, icon_label
from xaydungso.presentation.icons import Icon
from xaydungso.presentation.theme import (
    COLORS,
    CONTROL_HEIGHT,
    refresh_style,
    styled,
)

DETAIL_WIDTH = 360


def compact_checkbox(checkbox):
    """Shrink a Fluent CheckBox indicator to the 16px design size."""
    # One sheet: Fluent replaces (not merges) custom sheets on each call.
    sheet = (
        "CheckBox { background: transparent; }"
        " CheckBox::indicator { width: 14px; height: 14px; }"
    )
    setCustomStyleSheet(checkbox, sheet, sheet)
    checkbox.setCheckedColor(QColor(COLORS["primary"]), QColor(COLORS["primary"]))
    return checkbox


def check_click(table, event, toggle):
    """Handle presses in the checkbox column; True means the event was used."""
    if event.type() not in (
        QEvent.Type.MouseButtonPress,
        QEvent.Type.MouseButtonDblClick,
    ):
        return False
    index = table.indexAt(event.position().toPoint())
    if not index.isValid() or index.column() != 0:
        return False
    if event.type() == QEvent.Type.MouseButtonPress:
        toggle(index.row(), 0)
    return True


def deadline_info(data, now=None):
    """Deadline text, a short remaining-time hint and whether it is overdue."""
    if not data.deadline_at:
        return "", "", False
    deadline = datetime.fromisoformat(data.deadline_at).astimezone(LOCAL_ZONE)
    text = deadline.strftime("%d/%m/%Y %H:%M")
    if data.status is RecordStatus.COMPLETE:
        return text, "", False
    now = now or datetime.now(LOCAL_ZONE)
    days = (deadline.date() - now.date()).days
    if deadline < now:
        return text, f"Quá hạn {-days:02d} ngày" if days < 0 else "Quá hạn", True
    return text, "Hôm nay" if days == 0 else f"Còn {days:02d} ngày", False


STATUS_TONES = {RecordStatus.INCOMPLETE: "warning", RecordStatus.COMPLETE: "success"}


def status_badge(status, parent=None):
    """Outline chip shown in the table and detail pane."""
    return OutlineChip(status.value, STATUS_TONES[status], parent)


class StatusFilter(QFrame):
    """Segmented Tất cả / Chưa hoàn thành / Đã hoàn thành control with counts."""

    currentIndexChanged = pyqtSignal(int)
    LABELS = ("Tất cả", *(item.value for item in RecordStatus))

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("statusFilter")
        styled(
            self,
            """
            QFrame#statusFilter { background: transparent; border: none; }
            QPushButton { background: @surface; border: 1px solid @border;
                border-radius: 6px; }
            QPushButton:hover { background: @table_header; }
            QPushButton:focus { border-color: @accent; }
            QPushButton:checked { background: @primary; border-color: @primary; }
            QPushButton:checked:focus { border-color: @accent; }
            QLabel { background: transparent; color: @text_secondary;
                font-size: @fs_body; }
            QLabel[checked="true"] { color: @on_primary; font-weight: 600; }
            QLabel[role="count"] { background: @sidebar; border-radius: 8px;
                padding: 0 6px; font-size: @fs_tiny; }
            QLabel[role="count"][checked="true"] { background: @primary_hover;
                color: @on_primary; }
            """,
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.group = QButtonGroup(self)
        self.buttons, self.labels, self.counts = [], [], []
        for index, text in enumerate(self.LABELS):
            button = QPushButton(self)
            button.setCheckable(True)
            button.setFixedHeight(CONTROL_HEIGHT)
            button.setAccessibleName(text)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            inner = QHBoxLayout(button)
            inner.setContentsMargins(10, 3, 8, 3)
            inner.setSpacing(6)
            label = QLabel(text, button)
            count = QLabel("0", button)
            count.setProperty("role", "count")
            parts = (label, count)
            for part in parts:
                part.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
                inner.addWidget(part, 0, Qt.AlignmentFlag.AlignVCenter)
            self.group.addButton(button, index)
            layout.addWidget(button)
            self.buttons.append(button)
            self.labels.append((label, count))
        self.buttons[0].setChecked(True)
        self.group.idClicked.connect(self._clicked)
        self._restyle()

    def _clicked(self, index):
        self._restyle()
        self.currentIndexChanged.emit(index)

    def _restyle(self):
        for button, parts in zip(self.buttons, self.labels, strict=True):
            for part in parts:
                part.setProperty("checked", button.isChecked())
                part.style().unpolish(part)
                part.style().polish(part)
            button.setMinimumWidth(button.layout().sizeHint().width())

    def currentIndex(self):
        return self.group.checkedId()

    def setCurrentIndex(self, index):
        if index != self.currentIndex():
            self.buttons[index].setChecked(True)
            self._clicked(index)

    def status(self):
        index = self.currentIndex()
        return list(RecordStatus)[index - 1] if index > 0 else None

    def text(self, index):
        label, count = self.labels[index]
        return f"{label.text()}  {count.text()}"

    def set_counts(self, counts):
        for (_, label), count in zip(self.labels, counts, strict=True):
            label.setText(str(count))
        self._restyle()


class Pager(QWidget):
    """'Trang x / n' with previous/next and up to five page-number buttons."""

    pageChanged = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        styled(
            self,
            """
            QLabel { background: transparent; color: @text_secondary; font-size: @fs_tiny; }
            QPushButton { background: @surface; color: @ink; font-size: @fs_small;
                border: 1px solid @border; border-radius: 6px; }
            QPushButton:hover { background: @table_header; }
            QPushButton:focus { border-color: @accent; }
            QPushButton:checked { background: @primary; color: @on_primary;
                border-color: @primary; font-weight: 600; }
            QPushButton:disabled { color: @text_placeholder; background: @disabled_bg;
                border-color: @border_subtle; }
            """,
        )
        self.page, self.pages = 0, 1
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.label = QLabel(self)
        layout.addWidget(self.label)
        layout.addSpacing(4)
        self.previous = self._button("‹", lambda: self._go(self.page - 1))
        self.previous.setToolTip("Trang trước")
        layout.addWidget(self.previous)
        self.numbers = QHBoxLayout()
        self.numbers.setSpacing(4)
        layout.addLayout(self.numbers)
        self.next = self._button("›", lambda: self._go(self.page + 1))
        self.next.setToolTip("Trang sau")
        layout.addWidget(self.next)
        self.set(0, 1)

    def _button(self, text, action):
        button = QPushButton(text, self)
        button.setFixedSize(30, 30)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(action)
        return button

    def _go(self, page):
        if 0 <= page < self.pages and page != self.page:
            self.pageChanged.emit(page)

    def set(self, page, pages):
        self.page, self.pages = page, pages
        self.label.setText(f"Trang {page + 1} / {pages}")
        self.previous.setEnabled(page > 0)
        self.next.setEnabled(page < pages - 1)
        while self.numbers.count():
            self.numbers.takeAt(0).widget().deleteLater()
        first = max(0, min(page - 2, pages - 5))
        for number in range(first, min(pages, first + 5)):
            button = self._button(str(number + 1), lambda _, n=number: self._go(n))
            button.setCheckable(True)
            button.setChecked(number == page)
            self.numbers.addWidget(button)
        # Pages hidden on either side of the five shown.
        if first > 0:
            self.numbers.insertWidget(0, QLabel("…", self))
        if first + 5 < pages:
            self.numbers.addWidget(QLabel("…", self))


class RecordDetail(QFrame):
    """Read-only grouped view of the selected record."""

    closed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("recordDetail")
        self.setFixedWidth(DETAIL_WIDTH)
        styled(
            self,
            """
            QFrame#recordDetail { background: @surface; border: 1px solid @border;
                border-radius: 10px; }
            QLabel { background: transparent; color: @ink; font-size: @fs_body; }
            QLabel[role="title"] { font-size: @fs_heading; font-weight: 600; }
            QLabel[role="code"] { color: @text_secondary; font-family: @mono;
                font-size: @fs_mono; }
            QLabel[role="name"] { font-size: @fs_heading; font-weight: 600; }
            QLabel[role="group"] { font-size: @fs_heading; font-weight: 600; }
            QLabel[role="key"] { color: @text_secondary; font-size: @fs_small; }
            QLabel[role="value"] { font-size: @fs_body; }
            QLabel[role="value"][overdue="true"] { color: @danger; }
            QLabel[role="empty"] { color: @text_secondary; }
            QFrame[role="rule"] { background: @border_subtle; max-height: 1px;
                border: none; }
            QWidget#detailBody, QScrollArea { background: transparent; border: none; }
            QPushButton#closeDetail { background: transparent; border: none;
                border-radius: 4px; }
            QPushButton#closeDetail:hover { background: @hover; }
            QPushButton#closeDetail:focus { border: 1px solid @accent; }
            """,
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 12, 16, 12)
        outer.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(icon_label(Icon.DOCUMENT, 18, self, COLORS["primary"]))
        title = QLabel("Chi tiết hồ sơ", self)
        title.setProperty("role", "title")
        self.code = QLabel(self)
        self.code.setProperty("role", "code")
        self.close_button = QPushButton(self)
        self.close_button.setObjectName("closeDetail")
        self.close_button.setIcon(Icon.CLOSE.icon())
        self.close_button.setIconSize(QSize(12, 12))
        self.close_button.setFixedSize(24, 24)
        self.close_button.setToolTip("Đóng chi tiết")
        self.close_button.clicked.connect(self.closed.emit)
        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.close_button)
        outer.addLayout(header)

        # Who it is, its status and the everyday actions.
        self.summary = QWidget(self)
        self.summary.setObjectName("detailBody")
        summary = QVBoxLayout(self.summary)
        summary.setContentsMargins(0, 0, 0, 0)
        summary.setSpacing(4)
        self.name = QLabel(self.summary)
        self.name.setProperty("role", "name")
        self.name.setWordWrap(True)
        self.status = OutlineChip("", "neutral", self.summary)
        summary.addWidget(self.code)
        summary.addWidget(self.name)
        summary.addSpacing(2)
        summary.addWidget(self.status, 0, Qt.AlignmentFlag.AlignLeft)
        self.actions = QHBoxLayout()
        self.actions.setSpacing(8)
        self.actions.setContentsMargins(0, 8, 0, 0)
        summary.addLayout(self.actions)
        outer.addWidget(self.summary)
        rule = QFrame(self)
        rule.setProperty("role", "rule")
        outer.addWidget(rule)

        self.empty = QLabel(
            "Chọn một hồ sơ trong bảng để xem chi tiết.\nNhấp đúp để sửa nhanh.",
            self,
        )
        self.empty.setProperty("role", "empty")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setWordWrap(True)
        outer.addWidget(self.empty, 1)

        self.scroll = ScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("detailBody")
        self.body = QVBoxLayout(body)
        self.body.setContentsMargins(0, 4, 12, 4)
        self.body.setSpacing(12)
        self.values = {}
        self._group(
            "Thông tin người nộp",
            [
                ("applicant_name", "Họ và tên"),
                ("phone", "Số điện thoại"),
                ("address", "Địa chỉ"),
            ],
        )
        self._group(
            "Quy trình và thời gian",
            [
                ("received_at", "Ngày tiếp nhận"),
                ("deadline", "Hạn xử lý"),
                ("return_appointment_date", "Ngày hẹn trả"),
                ("handover_at", "Thời gian giao nhận"),
            ],
        )
        self._group(
            "Tình trạng và giao nhận",
            [
                ("drawing_stamp_status", "Bản vẽ đóng dấu"),
                ("permit_stamp_status", "Giấy phép đóng dấu"),
                ("signature_status", "Chữ ký"),
                ("recipient_name", "Người ký nhận"),
                ("notes", "Ghi chú"),
            ],
        )
        self.notes = self.values["notes"]
        self.body.addStretch()
        self.scroll.setWidget(body)
        outer.addWidget(self.scroll, 1)

        footer_rule = QFrame(self)
        footer_rule.setProperty("role", "rule")
        outer.addWidget(footer_rule)
        self.footer = QHBoxLayout()
        outer.addLayout(self.footer)
        self.show_record(None)

    def _group(self, title, rows):
        if self.body.count():
            rule = QFrame()
            rule.setProperty("role", "rule")
            self.body.addSpacing(4)
            self.body.addWidget(rule)
        heading = QLabel(title)
        heading.setProperty("role", "group")
        self.body.addWidget(heading)
        for name, label in rows:
            pair = QVBoxLayout()
            pair.setSpacing(1)
            key = QLabel(label)
            key.setProperty("role", "key")
            value = QLabel()
            value.setProperty("role", "value")
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            value.setWordWrap(True)
            value.setTextFormat(Qt.TextFormat.PlainText)
            pair.addWidget(key)
            if name == "deadline":
                line = QHBoxLayout()
                line.setSpacing(8)
                value.setWordWrap(False)
                self.deadline_hint = OutlineChip("", "neutral")
                line.addWidget(value)
                line.addWidget(self.deadline_hint)
                line.addStretch()
                pair.addLayout(line)
            else:
                pair.addWidget(value)
            self.values[name] = value
            self.body.addLayout(pair)

    def add_action(self, button, stretch=0):
        self.actions.addWidget(button, stretch)

    def add_danger(self, button):
        """Delete sits apart from the everyday actions, at the bottom."""
        self.footer.addWidget(button)

    def show_record(self, record):
        self.empty.setVisible(record is None)
        self.scroll.setVisible(record is not None)
        self.summary.setVisible(record is not None)
        self.close_button.setVisible(record is not None)
        if record is None:
            return
        data = record.data
        self.code.setText(data.record_code)
        deadline, hint, overdue = deadline_info(data)
        texts = {
            "applicant_name": data.applicant_name,
            "phone": data.phone,
            "address": data.address,
            "received_at": data.received_at,
            "deadline": deadline,
            "return_appointment_date": data.return_appointment_date,
            "handover_at": data.handover_at,
            "drawing_stamp_status": "Có" if data.drawing_stamp_status else "Chưa",
            "permit_stamp_status": "Có" if data.permit_stamp_status else "Chưa",
            "signature_status": "Đã ký" if data.signature_status else "Chưa ký",
            "recipient_name": data.recipient_name,
            "notes": data.notes or "Không có ghi chú.",
        }
        for name, text in texts.items():
            self.values[name].setText(text or "—")
        self.name.setText(data.applicant_name)
        self.status.set(data.status.value, STATUS_TONES[data.status])
        refresh_style(self.values["deadline"], overdue=overdue)
        self.deadline_hint.set(hint, "danger" if overdue else "warning")
        self.deadline_hint.setVisible(bool(hint))
