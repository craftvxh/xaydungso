"""Trích xuất tọa độ: one page with tabs for extraction and map management."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QStackedWidget, QVBoxLayout, QWidget
from qfluentwidgets import Pivot

from xaydungso.presentation.extraction_tab import ExtractionTab
from xaydungso.presentation.maps_tab import MapsTab
from xaydungso.presentation.tasks import TaskRunner
from xaydungso.presentation.theme import styled, ui_font

SHEET = """
QWidget#coordinates { background: @page; }
QLabel { background: transparent; color: @text; font-size: @fs_body; }
QLabel#coordinatesTitle { font-size: @fs_page; font-weight: 700; }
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
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(10)
        title = QLabel("Trích xuất tọa độ", self)
        title.setObjectName("coordinatesTitle")
        layout.addWidget(title)
        self.pivot = Pivot(self)
        self.stack = QStackedWidget(self)
        layout.addWidget(self.pivot, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.stack, 1)
        self.feedback = QLabel(self)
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

    def refresh(self):
        """Shown again: choose the default map if none is, and recheck the files."""
        self.extraction_tab.select_default()
        self.maps_tab.refresh()
