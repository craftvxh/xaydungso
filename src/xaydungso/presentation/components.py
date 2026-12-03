"""Display-only building blocks shared by the pages (design system v2.0)."""

from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QBrush, QColor, QPainter, QPalette, QPen
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QLabel,
    QStyle,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import TableItemDelegate, setCustomStyleSheet
from qfluentwidgets.components.widgets.check_box import CheckBoxIcon

from xaydungso.presentation.icons import colored_icon
from xaydungso.presentation.theme import (
    COLORS,
    CONTROL_HEIGHT,
    HEADER_HEIGHT,
    RADII,
    ROW_HEIGHT,
    TONES,
    qss,
    styled,
)

CHECK_SIZE = 16  # 16px boxes, 4px radius, primary when checked.
TEXT_INSET = 12  # Cell text: item padding below + Qt's ~3px text margin.


def icon_label(icon, size=16, parent=None, color=None):
    """A QLabel showing a Fluent icon pixmap (optionally recoloured)."""
    label = QLabel(parent)
    qicon = colored_icon(icon, color) if color else icon.icon()
    label.setPixmap(qicon.pixmap(QSize(size, size)))
    label.setFixedSize(size, size)
    return label


class PageHeader(QWidget):
    """[Icon] title, status extras, short description … actions on the right."""

    def __init__(self, title, icon, subtitle="", parent=None):
        super().__init__(parent)
        self.setObjectName("pageHeader")
        styled(
            self,
            """
            QWidget#pageHeader, QLabel { background: transparent; }
            QLabel#pageTitle { color: @ink; font-size: @fs_page; font-weight: 600; }
            QLabel#pageSubtitle { color: @text_secondary; font-size: @fs_small; }
            """,
        )
        # Same height and title line on every page, with or without a
        # subtitle, so the title does not jump when switching pages.
        self.setMinimumHeight(64)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 6, 0, 0)
        column.setSpacing(2)
        line = QHBoxLayout()
        line.setSpacing(12)
        line.addWidget(icon_label(icon, 24, self, COLORS["primary"]))
        self.title = QLabel(title, self)
        self.title.setObjectName("pageTitle")
        line.addWidget(self.title)
        self.extras = QHBoxLayout()  # Status shown beside the title.
        self.extras.setSpacing(8)
        line.addLayout(self.extras)
        line.addStretch()
        self.actions = QHBoxLayout()
        self.actions.setSpacing(8)
        line.addLayout(self.actions)
        holder = QWidget(self)
        holder.setObjectName("pageHeaderLine")
        holder.setStyleSheet("background: transparent;")
        holder.setLayout(line)
        line.setContentsMargins(0, 0, 0, 0)
        holder.setFixedHeight(CONTROL_HEIGHT)
        column.addWidget(holder)
        if subtitle:
            note = QLabel(subtitle, self)
            note.setObjectName("pageSubtitle")
            note.setContentsMargins(34, 0, 0, 0)  # Under the title, not the icon.
            column.addWidget(note)
        column.addStretch()

    def add_actions(self, *buttons):
        for button in buttons:
            self.actions.addWidget(button, 0, Qt.AlignmentFlag.AlignVCenter)


class FeedbackLabel(QLabel):
    """Page message line that takes no room while empty (pages end level)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWordWrap(True)
        self.hide()

    def setText(self, text):
        super().setText(text)
        self.setVisible(bool(text))

    def clear(self):
        super().clear()
        self.hide()


class StatCard(QFrame):
    """Icon accent card: tinted icon tile, big number, label, optional note."""

    def __init__(self, label, icon, tone="", parent=None, note=False):
        super().__init__(parent)
        self.setObjectName("statCard")
        foreground, background = TONES[tone]
        styled(
            self,
            """
            QFrame#statCard { background: @surface; border: 1px solid @border;
                border-radius: @r_panel; }
            QLabel { background: transparent; color: @ink; }
            QLabel#statIcon { background: %s; border-radius: @r_inner; }
            QLabel#statValue { font-size: @fs_stat; font-weight: 600; }
            QLabel#statValue[over="true"] { color: @danger; }
            QLabel#statLabel { font-size: @fs_body; }
            QLabel#statNote { color: @text_secondary; font-size: @fs_small; }
            """
            % COLORS[background],
        )
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 16, 16, 16)
        box.setSpacing(8)
        tile = icon_label(icon, 20, self, COLORS[foreground])
        tile.setObjectName("statIcon")
        tile.setFixedSize(36, 36)
        tile.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.value = QLabel("—", self)
        self.value.setObjectName("statValue")
        self.label = QLabel(label, self)
        self.label.setObjectName("statLabel")
        for widget in (tile, self.value, self.label):
            box.addWidget(widget)
        self.chip = OutlineChip("", tone or "neutral", self)
        self.chip.hide()
        self.note = QLabel(self)
        self.note.setObjectName("statNote")
        self.note.setVisible(note)
        if note:
            foot = QHBoxLayout()
            foot.setSpacing(8)
            foot.addWidget(self.chip)
            foot.addWidget(self.note)
            foot.addStretch()
            # Same height with and without a chip, so the row never jumps.
            holder = QWidget(self)
            holder.setStyleSheet("background: transparent;")
            foot.setContentsMargins(0, 0, 0, 0)
            holder.setLayout(foot)
            holder.setFixedHeight(24)
            box.addWidget(holder)


class OutlineChip(QLabel):
    """Status chip: coloured border and text on a transparent background."""

    def __init__(self, text="", tone="neutral", parent=None):
        super().__init__(text, parent)
        self.setFixedHeight(24)
        self.set_tone(tone)

    def set_tone(self, tone):
        self.tone = tone
        color = COLORS[TONES[tone][0]]
        styled(
            self,
            f"QLabel {{ background: transparent; color: {color};"
            f" border: 1px solid {color}; border-radius: 12px; padding: 0 10px;"
            " font-size: @fs_tiny; font-weight: 500; }",
        )

    def set(self, text, tone):
        self.setText(text)
        self.set_tone(tone)


class DotStatus(QLabel):
    """System state: a coloured dot followed by text (no border)."""

    SIZE = 8

    def __init__(self, text="", tone="neutral", parent=None):
        super().__init__(text, parent)
        styled(
            self,
            "QLabel { background: transparent; color: @text_secondary;"
            " padding-left: 14px; font-size: @fs_small; }",
        )
        self.set_tone(tone)

    def set_tone(self, tone):
        self.tone = tone
        self.update()

    def set(self, text, tone):
        self.setText(text)
        self.set_tone(tone)

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.text():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        token = "text_placeholder" if self.tone == "neutral" else TONES[self.tone][0]
        painter.setBrush(QColor(COLORS[token]))
        top = (self.height() - self.SIZE) / 2
        painter.drawEllipse(QRectF(0, top, self.SIZE, self.SIZE))
        painter.end()


class EmptyState(QWidget):
    """Centred icon + heading + muted line for a panel with nothing to list."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("emptyState")
        styled(
            self,
            """
            QWidget#emptyState, QLabel { background: transparent; }
            QLabel#emptyTitle { color: @ink; font-size: @fs_body; font-weight: 600; }
            QLabel#emptyText { color: @text_secondary; font-size: @fs_small; }
            """,
        )
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 16, 24, 24)
        box.setSpacing(8)
        box.addStretch()
        self.icon = QLabel(self)
        self.icon.setFixedSize(48, 48)
        self.icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title = QLabel(self)
        self.title.setObjectName("emptyTitle")
        self.message = QLabel(self)
        self.message.setObjectName("emptyText")
        self.message.setWordWrap(True)
        for label in (self.title, self.message):
            label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        box.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignHCenter)
        box.addSpacing(4)
        box.addWidget(self.title)
        box.addWidget(self.message)
        box.addStretch()
        self.hide()

    def show_state(self, icon, tone, title, message):
        foreground, background = TONES[tone]
        pixmap = colored_icon(icon, COLORS[foreground]).pixmap(QSize(24, 24))
        self.icon.setPixmap(pixmap)
        self.icon.setStyleSheet(
            f"background: {COLORS[background]}; border-radius: 24px;"
        )
        self.title.setText(title)
        self.message.setText(message)
        self.show()

    def clear(self):
        self.title.setText("")
        self.message.setText("")
        self.hide()


class MinimalDelegate(TableItemDelegate):
    """Row backgrounds, thin row and column lines and 16px checkboxes."""

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        if index.data(Qt.ItemDataRole.ForegroundRole) is None:
            for role in (QPalette.ColorRole.Text, QPalette.ColorRole.HighlightedText):
                option.palette.setColor(role, QColor(COLORS["ink"]))

    def _drawBackground(self, painter, option, index):
        # Fluent shrinks the rect by `margin`; fill the whole row instead.
        rect = option.rect.adjusted(0, -self.margin, 0, self.margin)
        own = index.data(Qt.ItemDataRole.BackgroundRole)
        if isinstance(own, QBrush) and own.style() != Qt.BrushStyle.NoBrush:
            painter.fillRect(rect, own)
        elif index.row() in self.selectedRows:
            painter.fillRect(rect, QColor(COLORS["selected"]))
        elif index.row() == self.hoverRow:
            painter.fillRect(rect, QColor(COLORS["table_header"]))
        line = QColor(COLORS["border_subtle"])
        painter.fillRect(rect.x(), rect.bottom(), rect.width(), 1, line)
        if not self._last_column(index.column()):
            painter.fillRect(rect.right(), rect.y(), 1, rect.height(), line)
        # Cell tables show the current cell; row tables already show the row.
        cells = (
            self.parent().selectionBehavior()
            == QAbstractItemView.SelectionBehavior.SelectItems
        )
        if cells and option.state & QStyle.StateFlag.State_HasFocus:
            painter.save()
            painter.setPen(QPen(QColor(COLORS["accent"]), 1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(QRectF(rect).adjusted(0.5, 0.5, -0.5, -1.5))
            painter.restore()

    def _last_column(self, column) -> bool:
        """The right-most visible column gets no line (the frame closes it)."""
        header = self.parent().horizontalHeader()
        for visual in range(header.count() - 1, -1, -1):
            logical = header.logicalIndex(visual)
            if not header.isSectionHidden(logical):
                return logical == column
        return True

    def _drawIndicator(self, painter, option, index):
        pass  # The selected row has its own background.

    def _drawCheckBox(self, painter, option, index):
        painter.save()
        state = Qt.CheckState(index.data(Qt.ItemDataRole.CheckStateRole))
        rect = QRectF(
            option.rect.x() + 16,
            option.rect.center().y() - CHECK_SIZE / 2 + 0.5,
            CHECK_SIZE,
            CHECK_SIZE,
        )
        if state == Qt.CheckState.Unchecked:
            painter.setPen(QPen(QColor(COLORS["text_placeholder"]), 1.5))
            painter.setBrush(QColor(COLORS["surface"]))
            painter.drawRoundedRect(rect, RADII["r_small"], RADII["r_small"])
        else:
            painter.setPen(QColor(COLORS["primary"]))
            painter.setBrush(QColor(COLORS["primary"]))
            painter.drawRoundedRect(rect, RADII["r_small"], RADII["r_small"])
            icon = (
                CheckBoxIcon.ACCEPT
                if state == Qt.CheckState.Checked
                else CheckBoxIcon.PARTIAL_ACCEPT
            )
            icon.render(painter, rect.adjusted(1, 1, -1, -1))
        painter.restore()


def minimal_table(table, *, row=ROW_HEIGHT, inset=TEXT_INSET):
    """Minimal table: tinted header, thin lines between rows and columns."""
    table.setItemDelegate(MinimalDelegate(table))
    table.setShowGrid(False)
    table.setAlternatingRowColors(False)
    table.setBorderVisible(False)
    table.setWordWrap(False)
    table.verticalHeader().hide()
    table.verticalHeader().setDefaultSectionSize(row)
    header = table.horizontalHeader()
    header.setFixedHeight(HEADER_HEIGHT)
    header.setDefaultAlignment(
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
    )
    sheet = qss(
        "QTableView { background: @surface; }"
        f" QTableView::item {{ padding-left: {inset - 3}px; padding-right: 6px; }}"
        " QHeaderView { background: @table_header; }"
        " QHeaderView::section { background-color: @table_header;"
        " color: @text_secondary; font-family: @font; font-size: @fs_tiny;"
        " font-weight: 600; border: none; border-bottom: 1px solid @border_subtle;"
        " border-right: 1px solid @border_subtle;"
        f" padding-left: {inset}px; padding-right: 8px; }}"
        " QHeaderView::section:last, QHeaderView::section:only-one"
        " { border-right: none; }"
    )
    setCustomStyleSheet(table, sheet, sheet)
    return table


def cell_holder(*widgets, left=TEXT_INSET, spacing=2):
    """Transparent table cell with widgets in a row, vertically centred."""
    holder = QWidget()
    holder.setObjectName("cellHolder")
    styled(holder, "QWidget#cellHolder { background: transparent; }")
    box = QHBoxLayout(holder)
    box.setContentsMargins(left, 0, 8, 0)
    box.setSpacing(spacing)
    for widget in widgets:
        box.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)
    box.addStretch()
    return holder
