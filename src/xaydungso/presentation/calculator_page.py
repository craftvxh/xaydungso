"""Tính toán: inputs on the left, results recalculated on the right. Nothing saved."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSplitter,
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
from xaydungso.presentation.components import PageHeader
from xaydungso.presentation.confirm import ConfirmBox
from xaydungso.presentation.icons import Icon
from xaydungso.presentation.theme import (
    CONTROL_HEIGHT,
    HEADER_HEIGHT,
    PANEL_GAP,
    SPLITTER,
    SPLITTER_WIDTH,
    refresh_style,
    style_controls,
    styled,
)

SHEET = (
    """
QWidget#calculator { background: @bg; }
QLabel { background: transparent; color: @ink; font-size: @fs_body; }
QFrame[role="panel"] { background: @surface; border: 1px solid @border;
    border-radius: 10px; }
QFrame[role="metric"] { background: @table_header; border: 1px solid @border_subtle;
    border-radius: 8px; }
QFrame[role="floorRow"] { background: transparent; border: none;
    border-bottom: 1px solid @border_subtle; }
QLabel[role="metricValue"] { font-size: @fs_stat; font-weight: 600; }
QLabel[role="metricValue"][over="true"] { color: @danger; }
QLabel[role="columnTitle"] { color: @text_secondary; font-size: @fs_tiny;
    font-weight: 600; }
QFrame#floorHead { background: @table_header; border: none;
    border-bottom: 1px solid @border_subtle; }
QLabel[role="panelTitle"] { font-size: @fs_heading; font-weight: 600; }
QLabel[role="muted"] { color: @text_secondary; font-size: @fs_small; }
QLabel[role="problems"] { color: @danger; font-size: @fs_small; }
QLabel[role="warnings"] { color: @warning; font-size: @fs_small; }
QLabel[role="value"] { font-size: @fs_body; font-weight: 600; }
QLabel[role="value"][over="true"] { color: @danger; }
QFrame[role="line"] { background: @border_subtle; border: none; }
QWidget#floorList, QScrollArea { background: transparent; border: none; }
"""
    + SPLITTER
)
NAME_WIDTH, COUNT_WIDTH = 92, 140
DELETE_WIDTH, SCROLL_WIDTH = 32, 12
LABELS = {
    "land": "Diện tích lô đất",
    "roof": "Chiều cao mái",
    "base": "Chiều cao nền",
    "area": "diện tích",
    "quantity": "số tầng trong nhóm",
    "height": "chiều cao",
}


# Shown large; the copied text keeps the order and labels of ROWS.
HIGHLIGHTS = ("building_density", "floor_area_ratio")
SCREEN_LABELS = {
    "floor_count": "Tổng số tầng",
    "total_height": "Chiều cao công trình",
}
COUNT_HINT = (
    "Số tầng giống nhau trong nhóm (cùng diện tích, cùng chiều cao). "
    "Diện tích và chiều cao nhập cho một tầng."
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
        layout.setContentsMargins(8, 4, 0, 5)
        layout.setSpacing(8)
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
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 4, 16, 12)
        layout.setSpacing(10)
        layout.addWidget(PageHeader("Tính toán", Icon.CALCULATOR, "", self))
        split = QSplitter(Qt.Orientation.Horizontal, self)
        split.setHandleWidth(SPLITTER_WIDTH)
        split.setChildrenCollapsible(False)
        split.addWidget(self._input_panel())
        split.addWidget(self._result_panel())
        split.setSizes([560, 460])
        layout.addWidget(split, 1)
        # MainWindow.closeEvent also writes here.
        self.feedback = QLabel(self)
        self.feedback.setWordWrap(True)
        self.feedback.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.feedback)
        self._add_row()
        style_controls(self)
        self._update()

    # Layout ---------------------------------------------------------------------

    def _panel(self, title):
        panel = QFrame(self)
        panel.setProperty("role", "panel")
        box = QVBoxLayout(panel)
        box.setContentsMargins(12, 10, 12, 12)
        box.setSpacing(8)
        box.addWidget(self._label(title, "panelTitle", panel))
        return panel, box

    def _label(self, text, role, parent):
        label = QLabel(text, parent)
        label.setProperty("role", role)
        label.setWordWrap(role in ("muted", "problems", "warnings"))
        label.setTextFormat(Qt.TextFormat.PlainText)
        return label

    def _input(self, name, unit, parent):
        label = QLabel(f"{LABELS[name]} ({unit})", parent)
        edit = LineEdit(parent)
        edit.setAccessibleName(label.text())
        edit.textChanged.connect(lambda _: self._edited())
        box = QVBoxLayout()
        box.setSpacing(4)
        box.addWidget(label)
        box.addWidget(edit)
        return edit, box

    def _input_panel(self):
        panel, box = self._panel("Thông số đầu vào")
        self.land, land_box = self._input("land", "m²", panel)
        box.addLayout(land_box)

        table = QVBoxLayout()
        table.setSpacing(0)
        head_frame = QFrame(panel)
        head_frame.setObjectName("floorHead")
        head_frame.setFixedHeight(HEADER_HEIGHT)
        head = QHBoxLayout(head_frame)
        head.setContentsMargins(8, 0, 0, 0)
        head.setSpacing(8)
        for text, width in (
            ("TẦNG", NAME_WIDTH),
            ("DIỆN TÍCH (M²)", 0),
            ("SỐ TẦNG TRONG NHÓM", COUNT_WIDTH),
            ("CHIỀU CAO (M)", 0),
            ("", DELETE_WIDTH + SCROLL_WIDTH),
        ):
            label = self._label(text, "columnTitle", head_frame)
            if width:
                label.setFixedWidth(width)
            if width == COUNT_WIDTH:
                label.setToolTip(COUNT_HINT)
            head.addWidget(label, 0 if width else 1)
        box.addSpacing(4)
        table.addWidget(head_frame)

        self.floor_list = QWidget()
        self.floor_list.setObjectName("floorList")
        self.floor_box = QVBoxLayout(self.floor_list)
        self.floor_box.setContentsMargins(0, 0, SCROLL_WIDTH, 0)
        self.floor_box.setSpacing(0)
        self.floor_box.addStretch()
        self.scroll = ScrollArea(panel)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setWidget(self.floor_list)
        self.scroll.setMinimumHeight(110)
        self.scroll.verticalScrollBar().rangeChanged.connect(self._reveal_last)
        table.addWidget(self.scroll, 1)
        box.addLayout(table, 1)
        self.add_button = TransparentPushButton(Icon.ADD, "Thêm nhóm tầng", panel)
        self.add_button.clicked.connect(self.add_floor)
        box.addWidget(self.add_button, 0, Qt.AlignmentFlag.AlignLeft)

        heights = QHBoxLayout()
        heights.setSpacing(8)
        self.roof, roof_box = self._input("roof", "m", panel)
        self.base, base_box = self._input("base", "m", panel)
        heights.addLayout(roof_box)
        heights.addLayout(base_box)
        box.addLayout(heights)

        self.missing = self._label("", "muted", panel)
        self.problems = self._label("", "problems", panel)
        box.addWidget(self.missing)
        box.addWidget(self.problems)
        self.reset_button = PushButton("Nhập lại", panel)
        self.reset_button.clicked.connect(self.reset)
        box.addWidget(self.reset_button, 0, Qt.AlignmentFlag.AlignRight)
        panel.setMinimumWidth(440)
        return panel

    def _result_panel(self):
        panel, box = self._panel("Kết quả")
        self.values = {}
        metrics = QHBoxLayout()
        metrics.setSpacing(PANEL_GAP)
        labels = {name: label for name, label, _ in ROWS}
        for name in HIGHLIGHTS:
            card = QFrame(panel)
            card.setProperty("role", "metric")
            inner = QVBoxLayout(card)
            inner.setContentsMargins(12, 8, 12, 8)
            inner.setSpacing(2)
            inner.addWidget(self._label(labels[name], "muted", card))
            inner.addWidget(self._value(name, labels[name], "metricValue", card))
            metrics.addWidget(card, 1)
        box.addLayout(metrics)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(7)
        grid.setColumnStretch(0, 1)
        rest = [row for row in ROWS if row[0] not in HIGHLIGHTS]
        for number, (name, label, _) in enumerate(rest):
            label = SCREEN_LABELS.get(name, label)
            value = self._value(name, label, "value", panel)
            grid.addWidget(QLabel(label, panel), number * 2, 0)
            grid.addWidget(value, number * 2, 1, Qt.AlignmentFlag.AlignRight)
            line = QFrame(panel)
            line.setProperty("role", "line")
            line.setFixedHeight(1)
            grid.addWidget(line, number * 2 + 1, 0, 1, 2)
        # Same order as the calculation and the copied text.
        self.values = {name: self.values[name] for name, _, _ in ROWS}
        box.addLayout(grid)
        self.warnings = self._label("", "warnings", panel)
        box.addWidget(self.warnings)
        box.addStretch(1)
        box.addWidget(
            self._label(
                "Diện tích xây dựng lấy theo diện tích tầng 1. Mật độ tối đa nội suy "
                "theo Bảng 2.8 QCVN 01:2021/BXD (nhà ở riêng lẻ), hệ số sử dụng đất "
                "không quá 7 lần, theo bảng tính đã cung cấp. Kết quả chỉ để tham khảo.",
                "muted",
                panel,
            )
        )
        self.copy_button = PrimaryPushButton("Sao chép kết quả", panel)
        self.copy_button.clicked.connect(self.copy)
        box.addWidget(self.copy_button, 0, Qt.AlignmentFlag.AlignRight)
        panel.setMinimumWidth(360)
        return panel

    def _value(self, name, label, role, parent):
        value = self._label(EMPTY, role, parent)
        value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        value.setAccessibleName(label)
        self.values[name] = value
        return value

    # Floor groups ---------------------------------------------------------------

    def _add_row(self):
        row = FloorRow(self.floor_list)
        row.changed.connect(self._edited)
        row.removed.connect(lambda: self.remove_floor(row))
        self.rows.append(row)
        self.floor_box.insertWidget(len(self.rows) - 1, row)  # Before the stretch.
        # Reading order for Tab: the row follows the previous one.
        before = self.rows[-2].delete if len(self.rows) > 1 else self.land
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
        if self.follow:
            bar = self.scroll.verticalScrollBar()
            bar.setValue(bar.maximum())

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
