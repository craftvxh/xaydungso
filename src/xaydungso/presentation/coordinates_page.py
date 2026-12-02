"""Trích xuất tọa độ: one page with tabs for extraction and map management."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QStackedWidget, QVBoxLayout, QWidget
from qfluentwidgets import Pivot, setCustomStyleSheet

from xaydungso.presentation.components import FeedbackLabel, PageHeader
from xaydungso.presentation.extraction_tab import ExtractionTab
from xaydungso.presentation.icons import Icon
from xaydungso.presentation.maps_tab import MapsTab
from xaydungso.presentation.tasks import TaskRunner
from xaydungso.presentation.theme import (
    CONTROL_HEIGHT,
    PAGE_MARGINS,
    PAGE_SPACING,
    qss,
    style_controls,
    styled,
    ui_font,
)

SHEET = """
QWidget#coordinates { background: transparent; }
QLabel { background: transparent; color: @ink; font-size: @fs_body; }
QStackedWidget { background: transparent; }
"""


class CoordinatesPage(QWidget):
    def __init__(self, maps, extraction, parent=None):
        super().__init__(parent)
        self.setObjectName("coordinates")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        styled(self, SHEET)
        # Own queue: AutoCAD may take a minute and must not block saving records.
        self.runner = TaskRunner(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(*PAGE_MARGINS)
        layout.setSpacing(PAGE_SPACING)
        layout.addWidget(
            PageHeader(
                "Trích xuất tọa độ",
                Icon.SCAN,
                "Trích xuất tọa độ từ hình ảnh và mở bản đồ AutoCAD",
                self,
            )
        )
        self.pivot = Pivot(self)
        sheet = qss(
            "PivotItem { color: @text_secondary; background: transparent;"
            " border: none; padding: 8px 12px; font-size: @fs_body; }"
            " PivotItem:hover { color: @ink; }"
            " PivotItem[isSelected=true] { color: @primary; font-weight: 600; }"
        )
        setCustomStyleSheet(self.pivot, sheet, sheet)
        self.pivot.setFixedHeight(CONTROL_HEIGHT)
        self.stack = QStackedWidget(self)
        layout.addWidget(self.pivot, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.stack, 1)
        self.feedback = FeedbackLabel(self)
        self.feedback.setWordWrap(True)
        self.feedback.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.feedback)
        self.maps_tab = MapsTab(maps, self.runner, self)
        self.maps_tab.message.connect(self.feedback.setText)
        self.extraction_tab = ExtractionTab(extraction, self.runner, self)
        self.extraction_tab.message.connect(self.feedback.setText)
        self.maps_tab.maps_changed.connect(self.extraction_tab.set_maps)
        self._add_tab(self.extraction_tab, "Trích xuất tọa độ")
        self._add_tab(self.maps_tab, "Quản lý bản đồ")
        self.pivot.setCurrentItem(self.extraction_tab.objectName())

    def _add_tab(self, widget, text):
        self.stack.addWidget(widget)
        item = self.pivot.addItem(
            widget.objectName(), text, lambda: self.stack.setCurrentWidget(widget)
        )
        item.setFont(ui_font())
        style_controls(widget)

    def refresh(self):
        """Shown again: choose the default map if none is, and recheck the files."""
        self.extraction_tab.select_default()
        self.maps_tab.refresh()
