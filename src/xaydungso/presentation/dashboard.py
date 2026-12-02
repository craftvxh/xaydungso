"""Fluent Dashboard consumes only the Application read model."""

import math

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont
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
    PushButton,
    ScrollArea,
    TableWidget,
    TransparentPushButton,
)

from xaydungso.application.dashboard import Dashboard, DashboardSnapshot, is_overdue
from xaydungso.domain.reminders import LOCAL_ZONE
from xaydungso.presentation.components import (
    DotStatus,
    EmptyState,
    OutlineChip,
    PageHeader,
    StatCard,
    cell_holder,
    icon_label,
    minimal_table,
)
from xaydungso.presentation.icons import Icon, colored_icon
from xaydungso.presentation.theme import (
    COLORS,
    ITEM_SPACING,
    PAGE_MARGINS,
    PAGE_SPACING,
    PANEL_GAP,
    PANEL_PADDING,
    PANEL_SPACING,
    mono_font,
    style_button,
    style_controls,
    styled,
)

SHEET = """
QWidget#dashboard { background: transparent; }
QLabel { background: transparent; color: @ink; font-size: @fs_body; }
QLabel#dashSubtitle { color: @text_secondary; font-size: @fs_small; }
QFrame[role="panel"] { background: @surface; border: 1px solid @border;
    border-radius: @r_panel; }
QLabel[role="panelTitle"] { font-size: @fs_heading; font-weight: 600; }
QFrame[role="reminder"] { background: @table_header; border: 1px solid @border_subtle;
    border-radius: @r_inner; }
QLabel[role="reminderTitle"] { font-size: @fs_body; font-weight: 600; }
QLabel[role="reminderText"] { color: @text_secondary; font-size: @fs_small; }
QLabel[role="reminderTime"] { color: @text_secondary; font-family: @mono; font-size: @fs_mono; }
QLabel[role="reminderTime"][today="true"] { color: @danger; font-weight: 600; }
QLabel[role="codeChip"] { color: @text_secondary; font-family: @mono;
    font-size: @fs_mono; }
QWidget#reminderList, QScrollArea { background: transparent; border: none; }
"""

METRICS = (
    ("total_records", "Tổng hồ sơ", Icon.FOLDER, ""),
    ("incomplete_records", "Chưa hoàn thành", Icon.HISTORY, "warning"),
    ("completed_records", "Đã hoàn thành", Icon.ACCEPT, "success"),
    ("due_soon", "Sắp đến hạn", Icon.INFO, "danger"),
)


def warning_text(item, as_of):
    """'Quá hạn' or 'Sắp hạn (Còn N giờ/phút)' for the attention table."""
    if is_overdue(item, as_of):
        return "Quá hạn"
    minutes = math.ceil((item.deadline_at - as_of).total_seconds() / 60)
    if minutes < 60:
        return f"Sắp hạn (Còn {minutes} phút)"
    return f"Sắp hạn (Còn {math.ceil(minutes / 60)} giờ)"


def relative_day(moment, as_of):
    days = (moment.date() - as_of.date()).days
    return {0: "Hôm nay", 1: "Ngày mai"}.get(days, "")


class DashboardPage(QWidget):
    open_records = pyqtSignal()
    open_reminders = pyqtSignal()
    open_record = pyqtSignal(int)
    add_record = pyqtSignal()
    loaded = pyqtSignal(object)

    def __init__(self, service: Dashboard, runner, parent=None):
        super().__init__(parent)
        self.setObjectName("dashboard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        styled(self, SHEET)
        self.service, self.runner = service, runner
        self.loading = False
        self.loaded_once = False
        self.upcoming_items = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(*PAGE_MARGINS)
        layout.setSpacing(PAGE_SPACING)

        header = PageHeader(
            "Tổng quan",
            Icon.HOME,
            "Tình hình hồ sơ, hạn xử lý và lịch nhắc",
            self,
        )
        self.sync = DotStatus("", "success", header)
        header.extras.addWidget(self.sync)
        self.refresh_button = PushButton(Icon.SYNC, "Tải lại", self)
        self.add_button = PrimaryPushButton(Icon.ADD, "Thêm hồ sơ", self)
        header.add_actions(self.refresh_button, self.add_button)
        layout.addWidget(header)
        self.feedback = QLabel(self)
        self.feedback.setObjectName("dashSubtitle")
        self.feedback.setWordWrap(True)
        layout.addWidget(self.feedback)

        # Four metric cards.
        cards = QHBoxLayout()
        cards.setSpacing(PANEL_GAP)
        self.metric_values, self.metric_notes, self.metric_chips = {}, {}, {}
        for key, label, icon, tone in METRICS:
            card = StatCard(label, icon, tone, self, note=True)
            cards.addWidget(card, 1)
            self.metric_values[key] = card.value
            self.metric_notes[key] = card.note
            self.metric_chips[key] = card.chip
        layout.addLayout(cards)

        # Workspace 65:35 — records due soon (left); system state and
        # upcoming reminders (right).
        panels = QHBoxLayout()
        panels.setSpacing(PANEL_GAP)
        attention = QFrame(self)
        attention.setProperty("role", "panel")
        attention_box = self._panel_box(attention)
        head = QHBoxLayout()
        head.setSpacing(ITEM_SPACING)
        head.addWidget(icon_label(Icon.INFO, 16, attention, COLORS["danger"]))
        attention_title = QLabel("Hồ sơ sắp đến hạn", attention)
        attention_title.setProperty("role", "panelTitle")
        self.attention_count = OutlineChip("", "danger", attention)
        self.attention_count.hide()
        self.records_button = TransparentPushButton("Xem tất cả →", attention)
        head.addWidget(attention_title)
        head.addWidget(self.attention_count)
        head.addStretch()
        head.addWidget(self.records_button)
        attention_box.addLayout(head)
        self.attention_empty = EmptyState(attention)
        self.attention_message = self.attention_empty.message
        attention_box.addWidget(self.attention_empty, 1)
        self.attention_table = self._attention_table(attention)
        attention_box.addWidget(self.attention_table, 1)
        panels.addWidget(attention, 65)

        upcoming = QFrame(self)
        upcoming.setProperty("role", "panel")
        upcoming_box = self._panel_box(upcoming)
        head = QHBoxLayout()
        head.setSpacing(ITEM_SPACING)
        head.addWidget(icon_label(Icon.RINGER, 16, upcoming, COLORS["ink"]))
        upcoming_title = QLabel("Lịch nhắc sắp tới", upcoming)
        upcoming_title.setProperty("role", "panelTitle")
        self.reminders_button = TransparentPushButton("Xem lịch nhắc →", upcoming)
        head.addWidget(upcoming_title)
        head.addStretch()
        head.addWidget(self.reminders_button)
        upcoming_box.addLayout(head)
        self.upcoming_empty = EmptyState(upcoming)
        self.upcoming_message = self.upcoming_empty.message
        upcoming_box.addWidget(self.upcoming_empty, 1)
        scroll = ScrollArea(upcoming)
        self.upcoming_scroll = scroll
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        holder = QWidget()
        holder.setObjectName("reminderList")
        self.upcoming_list = QVBoxLayout(holder)
        # Room for the overlay scroll bar so it never covers the cards.
        self.upcoming_list.setContentsMargins(0, 0, ITEM_SPACING, 0)
        self.upcoming_list.setSpacing(ITEM_SPACING)
        self.upcoming_list.addStretch()
        scroll.setWidget(holder)
        upcoming_box.addWidget(scroll, 1)
        panels.addWidget(upcoming, 35)
        layout.addLayout(panels, 1)

        style_controls(self)
        self.refresh_button.clicked.connect(self.refresh)
        self.add_button.clicked.connect(self.add_record.emit)
        self.records_button.clicked.connect(self.open_records.emit)
        self.reminders_button.clicked.connect(self.open_reminders.emit)
        self.timer = QTimer(self)
        self.timer.setInterval(30_000)
        self.timer.timeout.connect(self._automatic_refresh)
        self.timer.start()
        self.refresh()

    @staticmethod
    def _panel_box(panel):
        box = QVBoxLayout(panel)
        box.setContentsMargins(*(PANEL_PADDING,) * 4)
        box.setSpacing(PANEL_SPACING)
        return box

    def _attention_table(self, parent):
        table = TableWidget(parent)
        headers = ("MÃ HỒ SƠ", "HỌ VÀ TÊN", "ĐỊA CHỈ", "HẠN XỬ LÝ", "CẢNH BÁO", "")
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        minimal_table(table)
        header = table.horizontalHeader()
        for column, width in enumerate((112, 0, 0, 128, 152, 88)):
            if width:
                header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
                header.resizeSection(column, width)
            else:
                header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        return table

    def _automatic_refresh(self):
        if self.isVisible() and not self.runner.busy:
            self.refresh()

    def refresh(self):
        if self.loading:
            return
        self.loading = True
        self.refresh_button.setEnabled(False)
        if not self.loaded_once:
            # Later reloads keep the figures on screen until the new ones
            # arrive, so the page does not blank and jump every 30 seconds.
            self.feedback.setText("Đang tải dữ liệu…")
            self.feedback.show()
            self._clear()
        self.runner.submit(self.service.load, self._render, self._failed)

    def _clear(self):
        for key, value in self.metric_values.items():
            value.setText("—")
            self.metric_notes[key].setText("")
            self.metric_chips[key].hide()
        self.attention_table.setRowCount(0)
        self.attention_empty.clear()
        self.attention_count.hide()
        self._clear_upcoming()
        self.upcoming_empty.clear()

    def _clear_upcoming(self):
        for card in self.upcoming_items:
            self.upcoming_list.removeWidget(card)
            card.deleteLater()
        self.upcoming_items = []

    def _render(self, snapshot: DashboardSnapshot):
        self.loaded.emit(snapshot)
        self.loading = False
        self.loaded_once = True
        self.refresh_button.setEnabled(True)
        as_of = snapshot.as_of.astimezone(LOCAL_ZONE)
        self.feedback.setText("")
        self.feedback.hide()
        self.sync.setText(f"Đồng bộ: {as_of:%H:%M}")
        self.sync.setToolTip(f"Cập nhật lúc {as_of:%d/%m/%Y %H:%M:%S} (giờ Việt Nam)")
        overdue = snapshot.overdue_records
        values = {
            "total_records": snapshot.total_records,
            "incomplete_records": snapshot.incomplete_records,
            "completed_records": snapshot.completed_records,
            # Open records due within 24 hours (overdue ones counted apart).
            "due_soon": snapshot.attention_total - overdue,
        }
        for key, value in self.metric_values.items():
            value.setText(str(values[key]))
        notes = {
            "total_records": (None, "Toàn bộ hồ sơ trên hệ thống"),
            "incomplete_records": (None, "Đang trong quy trình"),
            "completed_records": (None, "Đã hoàn thành"),
            "due_soon": (
                (f"{overdue} quá hạn", "Trong 24 giờ tới")
                if overdue
                else (None, "Trong 24 giờ tới, không có hồ sơ quá hạn")
            ),
        }
        for key, (chip, note) in notes.items():
            self.metric_chips[key].setText(chip or "")
            self.metric_chips[key].setVisible(bool(chip))
            self.metric_notes[key].setText(note)
        self._render_attention(snapshot, as_of)
        self._render_upcoming(snapshot, as_of)

    def _render_attention(self, snapshot, as_of):
        items = snapshot.attention
        self.attention_count.setText(f"{snapshot.attention_total} hồ sơ")
        self.attention_count.setVisible(snapshot.attention_total > 0)
        if items:
            self.attention_empty.clear()
        else:
            self.attention_empty.show_state(
                Icon.ACCEPT,
                "success",
                "Không có hồ sơ cần chú ý",
                "Không có hồ sơ quá hạn hoặc đến hạn trong 24 giờ tới.",
            )
        table = self.attention_table
        table.setVisible(bool(items))
        table.setRowCount(len(items))
        for row, item in enumerate(items):
            overdue = is_overdue(item, as_of)
            deadline = item.deadline_at.astimezone(LOCAL_ZONE).strftime(
                "%d/%m/%Y %H:%M"
            )
            code = QTableWidgetItem(item.record_code)
            code.setIcon(
                colored_icon(
                    Icon.INFO if overdue else Icon.HISTORY,
                    COLORS["danger"] if overdue else COLORS["text_secondary"],
                )
            )
            for column, cell in enumerate(
                (
                    code,
                    QTableWidgetItem(item.applicant_name),
                    QTableWidgetItem(item.address),
                    QTableWidgetItem(deadline),
                )
            ):
                cell.setToolTip(cell.text())
                if column == 0:
                    cell.setFont(mono_font(weight=QFont.Weight.DemiBold))
                elif column == 3:
                    cell.setFont(mono_font())
                if column == 3 and overdue:
                    cell.setForeground(QColor(COLORS["danger"]))
                table.setItem(row, column, cell)
            text = warning_text(item, as_of)
            badge = OutlineChip(text, "danger" if overdue else "warning")
            table.setItem(row, 4, QTableWidgetItem())
            table.setCellWidget(row, 4, cell_holder(badge))
            detail = style_button(PushButton("Chi tiết"), "secondary", compact=True)
            detail.clicked.connect(lambda _, i=item.id: self.open_record.emit(i))
            table.setItem(row, 5, QTableWidgetItem())
            table.setCellWidget(row, 5, cell_holder(detail, left=8))

    def _render_upcoming(self, snapshot, as_of):
        self._clear_upcoming()
        self.upcoming_scroll.setVisible(bool(snapshot.upcoming))
        if snapshot.upcoming:
            self.upcoming_empty.clear()
        else:
            self.upcoming_empty.show_state(
                Icon.RINGER,
                "",
                "Không có lịch nhắc sắp tới",
                "Tạo lịch ở trang Nhắc nhở để nhận thông báo trước hạn.",
            )
        for index, reminder in enumerate(snapshot.upcoming):
            card = QFrame()
            card.setProperty("role", "reminder")
            box = QVBoxLayout(card)
            box.setContentsMargins(10, 8, 10, 8)
            box.setSpacing(4)
            top = QHBoxLayout()
            top.setSpacing(8)
            top.addWidget(icon_label(Icon.RINGER, 14, card, COLORS["ink"]))
            title = QLabel(reminder.title, card)
            title.setProperty("role", "reminderTitle")
            title.setWordWrap(True)
            top.addWidget(title, 1)
            if reminder.record_code:
                chip = QLabel(reminder.record_code, card)
                chip.setProperty("role", "codeChip")
                top.addWidget(chip, 0, Qt.AlignmentFlag.AlignTop)
            text = QLabel(
                f"Hồ sơ {reminder.record_code} · {reminder.record_name}"
                if reminder.record_code
                else "Không liên kết hồ sơ",
                card,
            )
            text.setProperty("role", "reminderText")
            text.setWordWrap(True)
            moment = reminder.notify_at.astimezone(LOCAL_ZONE)
            day = relative_day(moment, as_of)
            when = QLabel(
                f"{moment:%d/%m/%Y %H:%M}" + (f"  ({day})" if day else ""), card
            )
            when.setProperty("role", "reminderTime")
            when.setProperty("today", day == "Hôm nay")
            line = QHBoxLayout()
            line.setSpacing(8)
            line.addWidget(icon_label(Icon.HISTORY, 12, card, COLORS["text_secondary"]))
            line.addWidget(when, 1)
            box.addLayout(top)
            box.addWidget(text)
            box.addLayout(line)
            self.upcoming_list.insertWidget(index, card)
            self.upcoming_items.append(card)

    def _failed(self, _error):
        self.loading = False
        self.loaded_once = False  # Old figures are no longer trustworthy.
        self.refresh_button.setEnabled(True)
        self._clear()
        self.feedback.setText(
            "Không tải được tổng quan. Chọn Tải lại để thử lại; bạn vẫn có thể mở Hồ sơ hoặc Nhắc nhở."
        )
        self.feedback.show()
        self.attention_table.hide()
        self.upcoming_scroll.hide()
        for empty in (self.attention_empty, self.upcoming_empty):
            empty.show_state(
                Icon.INFO,
                "danger",
                "Chưa tải được dữ liệu",
                "Dữ liệu chưa tải được. Chọn Tải lại để thử lại.",
            )
