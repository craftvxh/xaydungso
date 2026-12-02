"""Tính toán: one vertical workspace (inputs, floors, results). Nothing saved."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    LineEdit,
    PrimaryPushButton,
    PushButton,
    ScrollArea,
    TransparentPushButton,
    TransparentToolButton,
)

from xaydungso.domain.calculator_form import (
    EMPTY,
    ROWS,
    FloorText,
    FormText,
    clipboard_text,
    display,
    evaluate,
    floor_names,
)
from xaydungso.presentation.components import (
    DotStatus,
    FeedbackLabel,
    PageHeader,
    StatCard,
    icon_label,
)
from xaydungso.presentation.confirm import ConfirmBox
from xaydungso.presentation.icons import Icon
from xaydungso.presentation.theme import (
    COLORS,
    CONTROL_HEIGHT,
    HEADER_HEIGHT,
    ITEM_SPACING,
    PAGE_MARGINS,
    PAGE_SPACING,
    PANEL_GAP,
    PANEL_PADDING,
    PANEL_SPACING,
    SPACE,
    refresh_style,
    style_controls,
    styled,
)

SHEET = """
QWidget#calculator, QWidget#calcBody, QWidget#floorList, QScrollArea {
    background: transparent; border: none; }
QLabel { background: transparent; color: @ink; font-size: @fs_body; }
QFrame[role="panel"] { background: @surface; border: 1px solid @border;
    border-radius: @r_panel; }
QFrame[role="floorRow"] { background: transparent; border: none;
    border-bottom: 1px solid @border_subtle; }
QLabel[role="columnTitle"] { color: @text_secondary; font-size: @fs_tiny;
    font-weight: 600; }
QFrame#floorHead { background: @table_header; border: none;
    border-bottom: 1px solid @border_subtle; }
QLabel[role="panelTitle"] { font-size: @fs_heading; font-weight: 600; }
QLabel[role="field"] { font-size: @fs_body; font-weight: 600; }
QLabel[role="muted"] { color: @text_secondary; font-size: @fs_small; }
QLabel[role="problems"] { color: @danger; font-size: @fs_small; }
QLabel[role="warnings"] { color: @warning; font-size: @fs_small; }
QLabel[role="value"] { font-size: @fs_body; font-weight: 600; }
QLabel[role="value"][over="true"] { color: @danger; }
QFrame[role="line"] { background: @border_subtle; border: none; }
"""
NAME_WIDTH, COUNT_WIDTH, DELETE_WIDTH = 92, 140, 32
# Below this page width the four result cards go 2 × 2 so their numbers fit.
METRIC_WRAP_WIDTH = 760
LABELS = {
    "land": "Diện tích lô đất",
    "roof": "Chiều cao mái",
    "base": "Chiều cao nền",
    "area": "diện tích",
    "quantity": "số tầng trong nhóm",
    "height": "chiều cao",
}


# Result cards, in this order; the copied text keeps the order and labels of ROWS.
HIGHLIGHTS = (
    ("building_density", Icon.LAYOUT),
    ("floor_area_ratio", Icon.LIBRARY),
    ("total_floor_area", Icon.CALCULATOR),
    ("total_height", Icon.SCROLL),
)
SCREEN_LABELS = {
    "floor_count": "Tổng số tầng",
    "total_height": "Chiều cao công trình",
}
COUNT_HINT = (
    "Số tầng giống nhau trong nhóm (cùng diện tích, cùng chiều cao). "
    "Diện tích và chiều cao nhập cho một tầng."
)
NOTE = (
    "Diện tích xây dựng lấy theo diện tích tầng 1. Mật độ tối đa nội suy "
    "theo Bảng 2.8 QCVN 01:2021/BXD (nhà ở riêng lẻ), hệ số sử dụng đất "
    "không quá 7 lần, theo bảng tính đã cung cấp. Kết quả chỉ để tham khảo."
)


def _mark(edit, message):
    """Red border and tooltip for a wrong value; restyle only when it changes."""
    edit.setToolTip(message)
    wrong = bool(message)
    if bool(edit.property("wrong")) != wrong:
        refresh_style(edit, wrong=wrong)


def _brief(items, limit, separator):
    """The first few messages, so that they never squeeze out the floor list."""
    text = separator.join(items[:limit])
    rest = len(items) - limit
    return f"{text}{separator}… và {rest} ô khác" if rest > 0 else text


class FloorRow(QFrame):
    """One floor group: area, quantity and height of floors that are alike."""

    changed = pyqtSignal()
    removed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty("role", "floorRow")
        layout = QHBoxLayout(self)
        # 4 + 36 + 3 + 1px divider: one 44px table row.
        layout.setContentsMargins(SPACE["s"], 4, SPACE["s"], 3)
        layout.setSpacing(ITEM_SPACING)
        self.name = QLabel(self)
        self.name.setFixedWidth(NAME_WIDTH)
        self.area, self.quantity, self.height_ = (LineEdit(self) for _ in range(3))
        self.quantity.setFixedWidth(COUNT_WIDTH)
        self.quantity.setText(FloorText().quantity)
        self.delete = TransparentToolButton(Icon.DELETE, self)
        style_controls(self)
        self.delete.setFixedSize(DELETE_WIDTH, CONTROL_HEIGHT)
        layout.addWidget(self.name)
        layout.addWidget(self.area, 1)
        layout.addWidget(self.quantity)
        layout.addWidget(self.height_, 1)
        layout.addWidget(self.delete)
        self.edits = {
            "area": self.area,
            "quantity": self.quantity,
            "height": self.height_,
        }
        for edit in self.edits.values():
            edit.textChanged.connect(lambda _: self.changed.emit())
        self.delete.clicked.connect(lambda: self.removed.emit())

    def text(self):
        return FloorText(**{name: edit.text() for name, edit in self.edits.items()})

    def set_name(self, name):
        self.name.setText(name)
        self.delete.setToolTip(f"Xóa {name}")
        for field, edit in self.edits.items():
            edit.setAccessibleName(f"{name}, {LABELS[field]}")


class CalculatorPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("calculator")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        styled(self, SHEET)
        self.rows: list[FloorRow] = []
        self.follow = False  # Keep the group just added in view.
        self.evaluation = evaluate(FormText())
        self.values = {}
        self.metric_columns = 0
        layout = QVBoxLayout(self)
        layout.setContentsMargins(*PAGE_MARGINS)
        layout.setSpacing(PAGE_SPACING)
        layout.addWidget(
            PageHeader(
                "Tính toán",
                Icon.CALCULATOR,
                "Mật độ xây dựng, hệ số sử dụng đất và chiều cao công trình",
                self,
            )
        )
        # One page scroll (no nested ones): sections keep their natural height,
        # top-aligned; the floor table grows with its groups.
        body = QWidget(self)
        body.setObjectName("calcBody")
        content = QVBoxLayout(body)
        content.setContentsMargins(0, 0, SPACE["s"], 0)  # Room for the scroll bar.
        content.setSpacing(PAGE_SPACING)
        content.addWidget(self._general_card(body))
        content.addWidget(self._floor_card(body))
        self.missing = self._label("", "muted", body)
        self.problems = self._label("", "problems", body)
        content.addWidget(self.missing)
        content.addWidget(self.problems)
        content.addLayout(self._results(body))
        content.addWidget(self._detail_card(body))
        self.warnings = self._label("", "warnings", body)
        content.addWidget(self.warnings)
        content.addLayout(self._note(body))
        content.addLayout(self._actions(body))
        content.addStretch(1)
        self.scroll = ScrollArea(self)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setWidget(body)
        self.scroll.verticalScrollBar().rangeChanged.connect(self._reveal_last)
        layout.addWidget(self.scroll, 1)
        # Same order as the calculation and the copied text.
        self.values = {name: self.values[name] for name, _, _ in ROWS}
        # MainWindow.closeEvent also writes here.
        self.feedback = FeedbackLabel(self)
        self.feedback.setWordWrap(True)
        self.feedback.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.feedback)
        self._add_row()
        style_controls(self)
        self._update()

    # Layout ---------------------------------------------------------------------

    def _panel(self, title, parent):
        panel = QFrame(parent)
        panel.setProperty("role", "panel")
        box = QVBoxLayout(panel)
        box.setContentsMargins(*(PANEL_PADDING,) * 4)
        box.setSpacing(PANEL_SPACING)
        box.addWidget(self._label(title, "panelTitle", panel))
        return panel, box

    def _label(self, text, role, parent):
        label = QLabel(text, parent)
        label.setProperty("role", role)
        label.setWordWrap(role in ("muted", "problems", "warnings"))
        label.setTextFormat(Qt.TextFormat.PlainText)
        return label

    def _input(self, name, unit, parent):
        label = self._label(f"{LABELS[name]} ({unit})", "field", parent)
        edit = LineEdit(parent)
        edit.setAccessibleName(label.text())
        edit.textChanged.connect(lambda _: self._edited())
        box = QVBoxLayout()
        box.setSpacing(SPACE["xs"])
        box.addWidget(label)
        box.addWidget(edit)
        return edit, box

    def _general_card(self, parent):
        panel, box = self._panel("Thông số chung", parent)
        fields = QHBoxLayout()
        fields.setSpacing(PANEL_SPACING)
        self.land, land_box = self._input("land", "m²", panel)
        self.roof, roof_box = self._input("roof", "m", panel)
        self.base, base_box = self._input("base", "m", panel)
        for field in (land_box, roof_box, base_box):
            fields.addLayout(field, 1)  # Three equal widths.
        box.addLayout(fields)
        return panel

    def _floor_card(self, parent):
        panel, box = self._panel("Thông số các tầng", parent)
        table = QVBoxLayout()
        table.setSpacing(0)
        head_frame = QFrame(panel)
        head_frame.setObjectName("floorHead")
        head_frame.setFixedHeight(HEADER_HEIGHT)
        head = QHBoxLayout(head_frame)
        head.setContentsMargins(SPACE["s"], 0, SPACE["s"], 0)
        head.setSpacing(ITEM_SPACING)
        for text, width in (
            ("TẦNG", NAME_WIDTH),
            ("DIỆN TÍCH (M²)", 0),
            ("SỐ TẦNG TRONG NHÓM", COUNT_WIDTH),
            ("CHIỀU CAO (M)", 0),
            ("", DELETE_WIDTH),
        ):
            label = self._label(text, "columnTitle", head_frame)
            if width:
                label.setFixedWidth(width)
            if width == COUNT_WIDTH:
                label.setToolTip(COUNT_HINT)
            head.addWidget(label, 0 if width else 1)
        table.addWidget(head_frame)
        # Rows sit straight in the card: its height follows their number.
        self.floor_list = QWidget(panel)
        self.floor_list.setObjectName("floorList")
        self.floor_box = QVBoxLayout(self.floor_list)
        self.floor_box.setContentsMargins(0, 0, 0, 0)
        self.floor_box.setSpacing(0)
        table.addWidget(self.floor_list)
        box.addLayout(table)
        foot = QHBoxLayout()
        foot.setSpacing(ITEM_SPACING)
        self.add_button = TransparentPushButton(Icon.ADD, "Thêm nhóm tầng", panel)
        self.add_button.clicked.connect(self.add_floor)
        self.floor_total = self._label("", "muted", panel)
        foot.addWidget(self.add_button)
        foot.addStretch()
        foot.addWidget(self.floor_total)
        box.addLayout(foot)
        return panel

    def _results(self, parent):
        section = QVBoxLayout()
        section.setSpacing(PANEL_SPACING)
        head = QHBoxLayout()
        head.addWidget(self._label("Kết quả tính toán", "panelTitle", parent))
        head.addStretch()
        # Results follow every keystroke: there is no calculate button.
        head.addWidget(DotStatus("Tự động cập nhật", "success", parent))
        section.addLayout(head)
        self.metric_grid = QGridLayout()
        self.metric_grid.setSpacing(PANEL_GAP)
        labels = {name: label for name, label, _ in ROWS}
        self.metric_cards = []
        for name, icon in HIGHLIGHTS:
            label = SCREEN_LABELS.get(name, labels[name])
            card = StatCard(label, icon, "neutral", parent)
            card.value.setProperty("role", "metricValue")
            card.value.setAccessibleName(label)
            card.value.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            self.values[name] = card.value
            self.metric_cards.append(card)
        self._place_metrics(4)
        section.addLayout(self.metric_grid)
        return section

    def _place_metrics(self, columns):
        """Four cards in one row, or 2 × 2 when the page is narrow."""
        self.metric_columns = columns
        for index, card in enumerate(self.metric_cards):
            self.metric_grid.addWidget(card, index // columns, index % columns)
        for column in range(4):
            self.metric_grid.setColumnStretch(column, 1 if column < columns else 0)

    def _detail_card(self, parent):
        panel, box = self._panel("Chỉ tiêu chi tiết", parent)
        grid = QGridLayout()
        grid.setHorizontalSpacing(SPACE["l"])
        grid.setVerticalSpacing(SPACE["s"])
        highlighted = {name for name, _ in HIGHLIGHTS}
        rest = [row for row in ROWS if row[0] not in highlighted]
        for number, (name, label, _) in enumerate(rest):
            label = SCREEN_LABELS.get(name, label)
            row, column = divmod(number, 2)  # Two key-value columns.
            cell = QHBoxLayout()
            cell.addWidget(QLabel(label, panel), 1)
            cell.addWidget(self._value(name, label, "value", panel))
            grid.addLayout(cell, row * 2, column)
            if row == 0:  # Divider between the two lines only.
                line = QFrame(panel)
                line.setProperty("role", "line")
                line.setFixedHeight(1)
                grid.addWidget(line, 1, column)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        box.addLayout(grid)
        return panel

    def _note(self, parent):
        note = QHBoxLayout()
        note.setSpacing(ITEM_SPACING)
        note.addWidget(
            icon_label(Icon.INFO, 16, parent, COLORS["text_secondary"]),
            0,
            Qt.AlignmentFlag.AlignTop,
        )
        note.addWidget(self._label(NOTE, "muted", parent), 1)
        return note

    def _actions(self, parent):
        actions = QHBoxLayout()
        actions.setSpacing(ITEM_SPACING)
        actions.addStretch()
        self.reset_button = PushButton(Icon.SYNC, "Nhập lại", parent)
        self.reset_button.clicked.connect(self.reset)
        self.copy_button = PrimaryPushButton("Sao chép kết quả", parent)
        self.copy_button.clicked.connect(self.copy)
        actions.addWidget(self.reset_button)
        actions.addWidget(self.copy_button)
        return actions

    def _value(self, name, label, role, parent):
        value = self._label(EMPTY, role, parent)
        value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        value.setAccessibleName(label)
        self.values[name] = value
        return value

    def resizeEvent(self, event):
        super().resizeEvent(event)
        columns = 2 if self.width() < METRIC_WRAP_WIDTH else 4
        if columns != self.metric_columns:
            self._place_metrics(columns)

    # Floor groups ---------------------------------------------------------------

    def _add_row(self):
        row = FloorRow(self.floor_list)
        row.changed.connect(self._edited)
        row.removed.connect(lambda: self.remove_floor(row))
        self.rows.append(row)
        self.floor_box.addWidget(row)
        # Reading order for Tab: the row follows the previous one.
        before = self.rows[-2].delete if len(self.rows) > 1 else self.base
        for widget in (*row.edits.values(), row.delete):
            QWidget.setTabOrder(before, widget)
            before = widget
        QWidget.setTabOrder(before, self.add_button)
        return row

    def _drop_row(self, row):
        self.rows.remove(row)
        self.floor_box.removeWidget(row)
        row.hide()
        row.deleteLater()

    def add_floor(self):
        row = self._add_row()
        self._edited()
        row.area.setFocus()
        # The list grows only once laid out: follow it until the next edit.
        self.follow = True
        self._reveal_last()

    def _reveal_last(self, *_):
        if self.follow and self.rows:
            # The new group and the add button under it stay in view.
            self.scroll.ensureWidgetVisible(self.add_button, 0, SPACE["l"])
            self.scroll.ensureWidgetVisible(self.rows[-1], 0, SPACE["s"])

    def remove_floor(self, row):
        if len(self.rows) > 1 and row in self.rows:
            index = self.rows.index(row)
            self._drop_row(row)
            self.rows[min(index, len(self.rows) - 1)].area.setFocus()
            self._edited()

    # Calculation ----------------------------------------------------------------

    def form(self):
        return FormText(
            self.land.text(),
            self.roof.text(),
            self.base.text(),
            tuple(row.text() for row in self.rows),
        )

    def _edited(self):
        self.follow = False
        self.feedback.clear()  # "Copied" no longer matches what is shown.
        self._update()

    def _update(self):
        form = self.form()
        self.evaluation = result = evaluate(form)
        names = floor_names([floor.quantity for floor in form.floors])
        for row, name in zip(self.rows, names, strict=True):
            row.set_name(name)
            row.delete.setEnabled(len(self.rows) > 1)
        missing, wrong = [], []
        messages = {}
        for problem in result.problems:
            label = LABELS[problem.field]
            if problem.floor is not None:
                label = f"{names[problem.floor]}, {label}"
            if problem.missing:
                missing.append(label)
            else:
                wrong.append(f"{label}: {problem.message}")
                messages[problem.field, problem.floor] = problem.message
        for field, edit in (
            ("land", self.land),
            ("roof", self.roof),
            ("base", self.base),
        ):
            _mark(edit, messages.get((field, None), ""))
        for index, row in enumerate(self.rows):
            for field, edit in row.edits.items():
                _mark(edit, messages.get((field, index), ""))
        self._show(self.missing, "Cần nhập: " + _brief(missing, 5, "; "), missing)
        self._show(self.problems, _brief(wrong, 2, "\n"), wrong)
        self._show(self.warnings, "\n".join(result.warnings), result.warnings)
        shown = display(result.results)
        for name, value in self.values.items():
            value.setText(shown[name])
            refresh_style(value, over=name in result.exceeded)
        count = shown["floor_count"]
        self.floor_total.setText(f"Tổng: {count} tầng" if count != EMPTY else "")
        self.copy_button.setEnabled(result.results.complete)
        self.reset_button.setEnabled(form != FormText())

    def _show(self, label, text, visible):
        label.setText(text if visible else "")
        label.setVisible(bool(visible))

    def copy(self):
        if self.evaluation.results.complete:
            QApplication.clipboard().setText(clipboard_text(self.evaluation))
            self.feedback.setText("Đã sao chép kết quả.")

    def reset(self):
        if self.form() == FormText():
            return
        box = ConfirmBox(
            "Nhập lại từ đầu?",
            "Mọi thông số đang nhập sẽ bị xóa và không lưu lại.",
            self.window(),
            yes="Nhập lại",
            no="Giữ lại",
        )
        if not box.exec():
            return
        while self.rows:
            self._drop_row(self.rows[-1])
        # Rows first: every text change below recalculates.
        self._add_row()
        for edit in (self.land, self.roof, self.base):
            edit.clear()
        self._edited()
        self.land.setFocus()
