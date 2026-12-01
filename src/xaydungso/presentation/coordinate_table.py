"""Editable STT / X / Y table. Shows doubts and errors; never changes a value."""

from dataclasses import dataclass, field

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor
from PyQt6.QtWidgets import QAbstractItemView, QHeaderView, QTableWidgetItem
from qfluentwidgets import TableWidget, setCustomStyleSheet

from xaydungso.domain.coordinate_parser import Checked, Level, check_rows
from xaydungso.domain.coordinate_table import Cell, Table
from xaydungso.presentation.theme import COLORS, mono_font, qss

HEADERS = ("STT", "X (m)", "Y (m)")
INDEX, X, Y = range(3)
COLUMN = {"x": X, "y": Y}
ERROR_BG, DOUBT_BG = "#fee2e2", COLORS["pending_bg"]


@dataclass
class Point:
    """One row as shown; `cells` keeps what recognition said about each value."""

    values: dict = field(default_factory=lambda: {"x": "", "y": ""})
    cells: dict = field(default_factory=lambda: {"x": Cell(), "y": Cell()})


class CoordinateTable(TableWidget):
    edited = pyqtSignal()  # The user changed, added or removed something.
    cell_selected = pyqtSignal(object)  # Source box of the current cell, or None.

    def __init__(self, parent=None):
        super().__init__(parent)
        self.points: list[Point] = []
        self.checked: Checked = check_rows([])
        self._filling = False
        self.setColumnCount(len(HEADERS))
        self.setHorizontalHeaderLabels(HEADERS)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked
            | QAbstractItemView.EditTrigger.EditKeyPressed
            | QAbstractItemView.EditTrigger.AnyKeyPressed
        )
        self.setWordWrap(False)
        self.setAlternatingRowColors(False)
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(36)
        header = self.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(INDEX, QHeaderView.ResizeMode.Fixed)
        header.resizeSection(INDEX, 64)
        header.setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        sheet = qss(
            "QTableView { gridline-color: @outline_soft; }"
            " QHeaderView::section { background-color: @surface_low; color: @muted;"
            " font-family: @font; font-size: @fs_tiny; font-weight: 600; border: none;"
            " border-bottom: 1px solid @outline_soft; padding-left: 19px; }"
        )
        setCustomStyleSheet(self, sheet, sheet)
        self.itemChanged.connect(self._changed)
        self.currentCellChanged.connect(lambda *_: self._current())

    # Data

    def rows(self) -> list[tuple[str, str]]:
        """(x, y) texts in order, as the user sees them."""
        return [(p.values["x"], p.values["y"]) for p in self.points]

    def doubts(self) -> int:
        return sum(c.suspicious for p in self.points for c in p.cells.values())

    def set_table(self, table: Table | None):
        self.points = [
            Point({"x": r.x.text, "y": r.y.text}, {"x": r.x, "y": r.y})
            for r in (table.rows if table else ())
        ]
        self._fill()

    def add_point(self):
        """After the current row, or at the end."""
        row = self.currentRow()
        row = row + 1 if row >= 0 else len(self.points)
        self.points.insert(row, Point())
        self._fill()
        self.setCurrentCell(row, X)
        self.edited.emit()

    def remove_point(self):
        row = self.currentRow()
        if 0 <= row < len(self.points):
            del self.points[row]
            self._fill()
            if self.points:
                self.setCurrentCell(min(row, len(self.points) - 1), X)
            self.edited.emit()

    def _fill(self):
        self._filling = True
        self.clearSelection()
        self.setCurrentCell(-1, -1)
        self.setRowCount(0)
        self.setRowCount(len(self.points))
        for row, point in enumerate(self.points):
            index = QTableWidgetItem(str(row + 1))
            index.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.setItem(row, INDEX, index)
            for name, column in COLUMN.items():
                item = QTableWidgetItem(point.values[name])
                item.setFont(mono_font("fs_body"))
                self.setItem(row, column, item)
        self._filling = False
        self._check()

    def _changed(self, item):
        if self._filling or item.column() == INDEX:
            return
        name = "x" if item.column() == X else "y"
        point = self.points[item.row()]
        text = item.text().strip()
        if text == point.values[name]:
            return
        point.values[name] = text
        # The user has taken responsibility for this value; keep where it was read.
        point.cells[name] = Cell(source=point.cells[name].source)
        self._check()
        self.edited.emit()

    def _check(self):
        self.checked = check_rows(self.rows())
        problems: dict[tuple[int, str], list] = {}
        for issue in self.checked.issues:
            if issue.row is not None:
                for name in issue.column:
                    problems.setdefault((issue.row, name), []).append(issue)
        self._filling = True
        for row, point in enumerate(self.points):
            for name, column in COLUMN.items():
                issues = problems.get((row, name), [])
                cell = point.cells[name]
                lines = [i.message for i in issues] + list(cell.reasons)
                if len(cell.readings) > 1:
                    lines.append("Các kết quả đọc: " + "  |  ".join(cell.readings))
                error = any(i.level is Level.ERROR for i in issues)
                item = self.item(row, column)
                item.setToolTip("\n".join(lines))
                color = ERROR_BG if error else DOUBT_BG if lines else None
                item.setBackground(QBrush(QColor(color)) if color else QBrush())
        self._filling = False

    def _current(self):
        row, column = self.currentRow(), self.currentColumn()
        if not 0 <= row < len(self.points):
            self.cell_selected.emit(None)
            return
        cells = self.points[row].cells
        if column in (X, Y):
            self.cell_selected.emit(cells["x" if column == X else "y"].source)
            return
        boxes = [c.source for c in cells.values() if c.source]
        self.cell_selected.emit(
            (
                min(b[0] for b in boxes),
                min(b[1] for b in boxes),
                max(b[2] for b in boxes),
                max(b[3] for b in boxes),
            )
            if boxes
            else None
        )
