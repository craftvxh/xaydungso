"""Create / edit reminder dialog laid out like the Stitch "Tạo lịch nhắc" design."""

from datetime import UTC, datetime, timedelta

from PyQt6.QtCore import QDateTime, Qt
from PyQt6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QVBoxLayout
from qfluentwidgets import CheckBox, ComboBox

from xaydungso.domain.records import ValidationError, format_duration
from xaydungso.domain.reminders import LOCAL_ZONE, make_deadline_reminder
from xaydungso.domain.templates import Template, render
from xaydungso.presentation.card_dialog import CardDialog
from xaydungso.presentation.components import OutlineChip, icon_label
from xaydungso.presentation.forms import DurationInput, deadline_input
from xaydungso.presentation.icons import Icon
from xaydungso.presentation.record_widgets import compact_checkbox
from xaydungso.presentation.theme import COLORS, CONTROL_HEIGHT

# Used when no saved templates are passed in (e.g. tests, missing store).
FALLBACK = (Template(None, "Mặc định", "Hồ sơ {{ma_ho_so}} — {{ho_ten}}", True),)
# Editing a reminder: its saved text stays unless another template is chosen.
KEEP_LABEL = "Giữ nội dung hiện tại"
# Record fields of a reminder with no linked record.
NO_RECORD = "—"


SHEET = """
QLabel[role="letter"] { background: @sidebar; color: @primary;
    border-radius: 11px; font-size: @fs_tiny; font-weight: 700; }
QLabel[role="section"] { font-size: @fs_heading; font-weight: 600; }
QFrame[role="rule"] { background: @border_subtle; border: none; }
QLabel[role="field"] { font-size: @fs_body; font-weight: 600; }
QLabel[role="hint"] { color: @text_secondary; font-size: @fs_small; }
QFrame#notifyBox { background: @sidebar; border: 1px solid @border; border-radius: @r_inner; }
QLabel#notifyIcon { background: @primary; border-radius: 18px; }
QLabel#notifyCaption { font-size: @fs_tiny; font-weight: 700; color: @primary; }
QLabel#notifyTime { background: @surface; border-radius: @r_control; padding: 3px 10px;
    font-size: @fs_heading; font-weight: 700; }
QLabel#notifyExplain { color: @text_secondary; font-size: @fs_small; }
QDateTimeEdit { background: @surface; border: 1px solid @border;
    border-radius: @r_control; padding: 0 10px; font-size: @fs_body; color: @ink; }
QDateTimeEdit:hover { border-color: @text_placeholder; }
QDateTimeEdit:focus { border-color: @accent; }
QDateTimeEdit::drop-down { border: none; background: transparent; width: 24px; }
"""


class ReminderDialog(CardDialog):
    def __init__(self, records, reminder=None, record=None, parent=None, templates=()):
        super().__init__(
            "Sửa lịch nhắc" if reminder else "Tạo lịch nhắc",
            Icon.RINGER,
            subtitle="Nhắc trước hạn xử lý, gửi qua Telegram và thông báo Windows",
            save_text="Lưu lịch nhắc",
            size=(700, 680),
            sheet=SHEET,
            parent=parent,
        )
        self.records_by_id = {item.id: item for item in records}
        self.templates = list(templates) or list(FALLBACK)
        self.kept = reminder["title"] if reminder else None

        # A. Reminder information.
        grid = self._section("A", "Thông tin lịch nhắc")
        self.link = ComboBox()
        self.link.addItem("Không liên kết hồ sơ (lịch độc lập)", userData=None)
        for item in records:
            self.link.addItem(
                f"{item.data.record_code}  —  {item.data.applicant_name}",
                userData=item.id,
            )
        record_id = (
            reminder["record_id"] if reminder else (record.id if record else None)
        )
        self.link.setCurrentIndex(max(0, self.link.findData(record_id)))
        self._place(grid, 0, 0, "Hồ sơ liên quan", self.link, span=2)
        initial = (
            reminder["deadline_at"]
            if reminder
            else (record.data.deadline_at if record else "")
        )
        self.deadline = deadline_input(None, initial)
        self.deadline.setDisplayFormat("dd/MM/yyyy HH:mm")
        self.deadline.setMinimumHeight(CONTROL_HEIGHT)
        self._place(
            grid,
            2,
            0,
            "Hạn xử lý *",
            self.deadline,
            hint="Gợi ý từ hạn xử lý của hồ sơ; có thể sửa",
        )
        seconds = reminder.get("lead_seconds") if reminder else None
        self.duration = DurationInput(seconds or 86400)
        self._place(
            grid,
            2,
            1,
            "Khoảng thời gian nhắc *",
            self.duration,
            hint="Thời điểm gửi = hạn xử lý trừ khoảng này",
        )
        self._notify_box()

        # B. Message content.
        grid = self._section("B", "Nội dung thông báo")
        self.template = ComboBox()
        self.template.addItems(
            [
                item.name + ("  (Mặc định)" if item.is_default else "")
                for item in self.templates
            ]
            + ([KEEP_LABEL] if self.kept is not None else [])
        )
        self._place(
            grid,
            0,
            0,
            "Chọn mẫu thông báo sẵn có",
            self.template,
            span=2,
            hint="Quản lý mẫu ở Nhắc nhở → Cấu hình",
        )
        self.enable_background = compact_checkbox(
            CheckBox("Bật nhắc nền sau khi lưu lịch")
        )
        self.enable_background.setChecked(True)
        self.body.addWidget(self.enable_background)
        self.body.addStretch()

        info = QHBoxLayout()
        info.setSpacing(8)
        info.addWidget(icon_label(Icon.INFO, 14, None, COLORS["text_secondary"]))
        note = QLabel("Gửi theo mốc đã tính khi nhắc nền đang bật, trong 07:00–23:00")
        note.setProperty("role", "hint")
        info.addWidget(note, 1)
        self.footer_left.insertLayout(0, info)

        # The text comes from the chosen template (no editor, no preview).
        if reminder:
            self.template.setCurrentIndex(len(self.templates))  # Keep it.
        else:
            default = next(
                (i for i, item in enumerate(self.templates) if item.is_default), 0
            )
            self.template.setCurrentIndex(default)
            self.link.currentIndexChanged.connect(self.record_changed)
        self.deadline.dateTimeChanged.connect(self.update_preview)
        self.duration.seconds.textChanged.connect(self.update_preview)
        self.update_preview()

    # Layout helpers -----------------------------------------------------------------

    def _section(self, letter, title):
        if self.body.count():
            rule = QFrame()
            rule.setProperty("role", "rule")
            rule.setFixedHeight(1)
            self.body.addSpacing(4)
            self.body.addWidget(rule)
        head = QHBoxLayout()
        head.setSpacing(12)
        badge = QLabel(letter)
        badge.setProperty("role", "letter")
        badge.setFixedSize(22, 22)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label = QLabel(title)
        label.setProperty("role", "section")
        head.addWidget(badge)
        head.addWidget(label)
        head.addStretch()
        self.body.addLayout(head)
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(6)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self.body.addLayout(grid)
        return grid

    @staticmethod
    def _place(grid, row, column, label, widget, *, span=1, hint=""):
        caption = QLabel(
            label.replace(" *", f" <span style='color:{COLORS['danger']}'>*</span>")
        )
        caption.setProperty("role", "field")
        grid.addWidget(caption, row, column, 1, span)
        grid.addWidget(widget, row + 1, column, 1, span)
        if hint:
            note = QLabel(hint)
            note.setProperty("role", "hint")
            note.setWordWrap(True)
            grid.addWidget(note, row + 2, column, 1, span)

    def _notify_box(self):
        box = QFrame()
        box.setObjectName("notifyBox")
        row = QHBoxLayout(box)
        row.setContentsMargins(14, 12, 14, 12)
        row.setSpacing(12)
        icon = icon_label(Icon.SEND, 16, box, COLORS["on_primary"])
        icon.setObjectName("notifyIcon")
        icon.setFixedSize(36, 36)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        texts = QVBoxLayout()
        texts.setSpacing(8)
        line = QHBoxLayout()
        line.setSpacing(12)
        caption = QLabel("THỜI ĐIỂM GỬI THÔNG BÁO DỰ KIẾN:", box)
        caption.setObjectName("notifyCaption")
        self.notify_time = QLabel("—", box)
        self.notify_time.setObjectName("notifyTime")
        self.notify_chip = OutlineChip("", "neutral", box)
        line.addWidget(caption)
        line.addWidget(self.notify_time)
        line.addWidget(self.notify_chip)
        line.addStretch()
        self.preview = QLabel(box)
        self.preview.setObjectName("notifyExplain")
        self.preview.setWordWrap(True)
        self.preview.setTextFormat(Qt.TextFormat.RichText)
        texts.addLayout(line)
        texts.addWidget(self.preview)
        row.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)
        row.addLayout(texts, 1)
        self.body.addSpacing(4)
        self.body.addWidget(box)

    # Behaviour ---------------------------------------------------------------------

    def message(self):
        """The text to send: the chosen template filled in, or the kept one."""
        index = self.template.currentIndex()
        if index >= len(self.templates):
            return self.kept
        record = self.records_by_id.get(self.link.currentData())
        return render(
            self.templates[index].body,
            {
                "ma_ho_so": record.data.record_code if record else NO_RECORD,
                "ho_ten": (record.data.applicant_name if record else "") or NO_RECORD,
                "han_xu_ly": f"{self._deadline():%d/%m/%Y %H:%M}",
            },
        )

    def value(self):
        text = self.message()
        if not text.strip():
            raise ValidationError("Mẫu thông báo đang chọn không có nội dung.")
        return dict(
            title=text,
            lead_seconds=self.duration.value(True),
            deadline_at=self._deadline(),
            record_id=self.link.currentData(),
        )

    def _deadline(self):
        return self.deadline.dateTime().toPyDateTime().replace(tzinfo=None)

    def record_changed(self, *_):
        record = self.records_by_id.get(self.link.currentData())
        if record is not None and record.data.deadline_at:
            initial = datetime.fromisoformat(record.data.deadline_at).astimezone(
                LOCAL_ZONE
            )
            self.deadline.setDateTime(
                QDateTime.fromString(
                    initial.strftime("%Y-%m-%d %H:%M:%S"), "yyyy-MM-dd HH:mm:ss"
                )
            )

    def update_preview(self, *_):
        deadline = self._deadline().replace(tzinfo=LOCAL_ZONE)
        try:
            lead = self.duration.value(True)
            result = make_deadline_reminder(
                self.message().strip() or "Xem trước", self._deadline(), lead
            )
        except ValidationError as error:
            self.notify_time.setText("—")
            self._chip(False)
            self.preview.setText(str(error))
            return
        requested = (deadline.astimezone(UTC) - timedelta(seconds=lead)).astimezone(
            LOCAL_ZONE
        )
        notify = result.notify_at.astimezone(LOCAL_ZONE)
        self.notify_time.setText(f"{notify:%d/%m/%Y %H:%M}")
        self._chip(True)
        moved = notify != requested
        self.preview.setText(
            f"Giải thích: Hạn xử lý <b>{deadline:%d/%m/%Y %H:%M}</b> trừ đi "
            f"<b>{format_duration(lead)}</b> = {requested:%d/%m/%Y %H:%M}. "
            + (
                "Mốc này ngoài khung 07:00–23:00 hoặc đã qua nên được dời theo quy tắc. "
                if moved
                else "Nằm trong khung gửi 07:00–23:00. "
            )
            + "Cần bật nhắc nền để gửi."
        )

    def _chip(self, valid):
        self.notify_chip.set(
            "Hợp lệ" if valid else "Chưa hợp lệ", "success" if valid else "danger"
        )
