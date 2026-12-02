"""Hướng dẫn popup: a tab's PDF guide, zoomable and scrolled page by page."""

from PyQt6.QtCore import QEvent, Qt, QTimer
from PyQt6.QtGui import QImage, QKeySequence, QPixmap, QShortcut
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget
from qfluentwidgets import PushButton, ScrollArea

from xaydungso.presentation.card_dialog import CardDialog
from xaydungso.presentation.components import EmptyState, PageHeader
from xaydungso.presentation.icons import Icon
from xaydungso.presentation.theme import SPACE, style_button

ZOOM_MIN, ZOOM_MAX, ZOOM_STEP = 0.5, 3.0, 1.25
SCREEN_PPI = 96  # Logical pixels per inch at 100 %.
PAGE_GAP = SPACE["ms"]
PAGE_MARGIN = SPACE["m"]

SHEET = """
QWidget#guidePages { background: @table_header; }
QLabel#guidePage { background: white; border: 1px solid @border_subtle; }
QLabel#guideZoom, QLabel#guidePageNumber { color: @text_secondary; font-size: @fs_small; }
"""


class GuideDialog(CardDialog):
    """Read only: zoom (buttons, Ctrl + wheel, Ctrl +/-), fit width, scroll."""

    def __init__(self, guides, name, tab_title, parent=None):
        super().__init__(
            f"Hướng dẫn — {tab_title}",
            Icon.DOCUMENT,
            cancel_text="Đóng",
            size=(960, 820),
            sheet=SHEET,
            parent=parent,
        )
        self.save_button.hide()
        self.body.setContentsMargins(0, 0, 0, 0)
        self.document = None
        self.zoom = 1.0
        self.fit = True  # Follow the window width until the user zooms.
        self.pages = []
        self.rendered = {}  # Page index → zoom it was drawn at.

        tools = QHBoxLayout()
        tools.setSpacing(SPACE["s"])
        self.zoom_out_button = PushButton("Thu nhỏ", self)
        self.zoom_in_button = PushButton("Phóng to", self)
        self.fit_button = PushButton("Vừa chiều rộng", self)
        for button in (self.zoom_out_button, self.zoom_in_button, self.fit_button):
            style_button(button, "secondary")
            tools.addWidget(button)
        self.zoom_label = QLabel(self)
        self.zoom_label.setObjectName("guideZoom")
        self.zoom_label.setMinimumWidth(44)
        self.page_label = QLabel(self)
        self.page_label.setObjectName("guidePageNumber")
        tools.addWidget(self.zoom_label)
        tools.addSpacing(SPACE["s"])
        tools.addWidget(self.page_label)
        self.footer.insertLayout(0, tools)
        self.zoom_out_button.clicked.connect(
            lambda: self.set_zoom(self.zoom / ZOOM_STEP)
        )
        self.zoom_in_button.clicked.connect(
            lambda: self.set_zoom(self.zoom * ZOOM_STEP)
        )
        self.fit_button.clicked.connect(self.fit_width)
        for keys, step in (
            ("Ctrl++", ZOOM_STEP),
            ("Ctrl+=", ZOOM_STEP),
            ("Ctrl+-", 1 / ZOOM_STEP),
        ):
            QShortcut(QKeySequence(keys), self).activated.connect(
                lambda step=step: self.set_zoom(self.zoom * step)
            )

        self.scroll = ScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        holder = QWidget()
        holder.setObjectName("guidePages")
        self.column = QVBoxLayout(holder)
        self.column.setContentsMargins(
            PAGE_MARGIN, PAGE_MARGIN, PAGE_MARGIN, PAGE_MARGIN
        )
        self.column.setSpacing(PAGE_GAP)
        self.column.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.scroll.setWidget(holder)
        self.body.addWidget(self.scroll, 1)
        self.scroll.viewport().installEventFilter(self)
        self.scroll.verticalScrollBar().valueChanged.connect(self._scrolled)
        self.scroll.horizontalScrollBar().valueChanged.connect(self._schedule)
        self.empty = EmptyState(self)
        self.body.addWidget(self.empty, 1)
        # Draw only after the layout settles (and once per burst of events).
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(0)
        self.timer.timeout.connect(self._render_visible)

        if not guides.exists(name):
            self._failed(
                f"Chép file {name}.pdf vào thư mục guides rồi bấm Hướng dẫn lại.",
                "Chưa có hướng dẫn cho tab này",
                "info",
            )
            return
        try:
            self.document = guides.open(name)
        except RuntimeError as error:
            self._failed(str(error))
            return
        for _ in range(len(self.document)):
            page = QLabel(holder)
            page.setObjectName("guidePage")
            page.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.column.addWidget(page, 0, Qt.AlignmentFlag.AlignHCenter)
            self.pages.append(page)
        self._layout_pages()

    # Zoom ---------------------------------------------------------------------

    def _points_to_pixels(self, points):
        return round(points * self.zoom * SCREEN_PPI / 72)

    def set_zoom(self, zoom, fit=False):
        if self.document is None:
            return
        self.fit = fit
        zoom = min(ZOOM_MAX, max(ZOOM_MIN, zoom))
        if abs(zoom - self.zoom) < 1e-3 and self.pages[0].width() > 0:
            self._update_labels()
            return
        # Keep the same spot of the document in view.
        bar = self.scroll.verticalScrollBar()
        anchor = bar.value() / max(1, bar.maximum()) if bar.maximum() else 0
        self.zoom = zoom
        self._layout_pages()
        self.scroll.widget().adjustSize()
        bar.setValue(round(anchor * bar.maximum()))

    def fit_width(self):
        if self.document is None:
            return
        widest = max(width for width, _ in self.document.sizes)
        room = self.scroll.viewport().width() - 2 * PAGE_MARGIN - 2
        self.set_zoom(room / (widest * SCREEN_PPI / 72), fit=True)

    def _layout_pages(self):
        for index, page in enumerate(self.pages):
            width, height = self.document.sizes[index]
            page.setFixedSize(
                self._points_to_pixels(width), self._points_to_pixels(height)
            )
            if index in self.rendered:
                page.clear()  # Redrawn at the new zoom when it is in view.
        self.rendered.clear()
        self._update_labels()
        self._schedule()

    def _update_labels(self):
        self.zoom_label.setText(f"{round(self.zoom * 100)}%")
        self.zoom_out_button.setEnabled(self.zoom > ZOOM_MIN + 1e-3)
        self.zoom_in_button.setEnabled(self.zoom < ZOOM_MAX - 1e-3)
        self._scrolled()

    # Scrolling and drawing --------------------------------------------------------

    def current_page(self):
        """The page under the upper third of the view (1-based)."""
        if not self.pages:
            return 0
        line = (
            self.scroll.verticalScrollBar().value()
            + self.scroll.viewport().height() // 3
        )
        for number, page in enumerate(self.pages, 1):
            if page.geometry().bottom() + PAGE_GAP >= line:
                return number
        return len(self.pages)

    def _scrolled(self, *_):
        if self.pages:
            self.page_label.setText(f"Trang {self.current_page()} / {len(self.pages)}")
        self._schedule()

    def _schedule(self, *_):
        if self.pages:
            self.timer.start()

    def _render_visible(self):
        top = self.scroll.verticalScrollBar().value()
        bottom = top + self.scroll.viewport().height()
        ratio = self.devicePixelRatioF()
        for index, page in enumerate(self.pages):
            area = page.geometry()
            # One screen of margin so the next page is ready when it scrolls in.
            if (
                area.bottom() < top - area.height()
                or area.top() > bottom + area.height()
            ):
                continue
            if self.rendered.get(index) == self.zoom:
                continue
            try:
                image = self.document.render(index, self.zoom * SCREEN_PPI * ratio)
            except RuntimeError as error:
                self._failed(str(error))
                return
            picture = QImage(
                image.data,
                image.width,
                image.height,
                image.stride,
                QImage.Format.Format_RGB888,
            ).copy()  # Own the pixels; image.data is freed with `image`.
            pixmap = QPixmap.fromImage(picture)
            pixmap.setDevicePixelRatio(ratio)
            page.setPixmap(pixmap)
            self.rendered[index] = self.zoom

    def _failed(self, message, title="Không xem được hướng dẫn", tone="danger"):
        self.scroll.hide()
        for widget in (self.zoom_out_button, self.zoom_in_button, self.fit_button):
            widget.setEnabled(False)
        self.zoom_label.clear()
        self.page_label.clear()
        self.empty.show_state(Icon.DOCUMENT, tone, title, message)
        self.empty.show()

    # Events ---------------------------------------------------------------------

    def eventFilter(self, watched, event):
        if (
            watched is self.scroll.viewport()
            and event.type() == QEvent.Type.Wheel
            and event.modifiers() & Qt.KeyboardModifier.ControlModifier
        ):
            step = ZOOM_STEP if event.angleDelta().y() > 0 else 1 / ZOOM_STEP
            self.set_zoom(self.zoom * step)
            return True
        return super().eventFilter(watched, event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.fit:
            QTimer.singleShot(0, self.fit_width)

    def showEvent(self, event):
        super().showEvent(event)
        if self.fit:
            QTimer.singleShot(0, self.fit_width)

    def done(self, result):
        if self.document is not None:
            self.document.close()
            self.document = None
            self.pages = []
        super().done(result)


def add_guide(page, guides, name, tab_title):
    """Hướng dẫn button first in the tab's header (always shown; a missing PDF
    opens the viewer with a "Chưa có hướng dẫn" note)."""
    if guides is None:
        return None
    header = page.findChild(PageHeader)
    if header is None:
        return None
    button = PushButton(Icon.DOCUMENT, "Hướng dẫn", header)
    style_button(button, "secondary")
    button.setToolTip(f"Xem hướng dẫn tab {tab_title}")
    button.clicked.connect(
        lambda: GuideDialog(guides, name, tab_title, page.window()).exec()
    )
    header.actions.insertWidget(0, button, 0, Qt.AlignmentFlag.AlignVCenter)
    return button
