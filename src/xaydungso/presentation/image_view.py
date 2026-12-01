"""Zoomable image with drag and drop, area selection and cell highlighting."""

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont, QImage, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QFrame, QGraphicsScene, QGraphicsView

from xaydungso.presentation.icons import Icon, colored_icon
from xaydungso.presentation.theme import COLORS, ui_font

EMPTY_TITLE = "Chưa có ảnh tọa độ"
EMPTY = "Kéo thả ảnh vào đây, dán bằng Ctrl+V\nhoặc nhấn “Chọn ảnh”"


def to_qimage(image) -> QImage:
    """Copy a BGR or grayscale array; never shares memory with it."""
    height, width = image.shape[:2]
    if image.ndim == 2:
        kind, stride = QImage.Format.Format_Grayscale8, width
    else:
        kind, stride = QImage.Format.Format_BGR888, width * 3
    return QImage(image.tobytes(), width, height, stride, kind).copy()


class ImageView(QGraphicsView):
    dropped = pyqtSignal(str)  # Path of a dropped file.
    area_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setBackgroundBrush(QBrush(QColor(COLORS["table_header"])))
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setAcceptDrops(True)
        self.pixmap = None
        self.area = None  # QRectF in image pixels, or None.
        self.mark = None  # QRectF of the cell being checked.
        self.fitted = True
        self._start = None

    # Content

    def show_image(self, image):
        self.scene().clear()
        self.area = self.mark = None
        self.pixmap = None
        if image is not None:
            item = self.scene().addPixmap(QPixmap.fromImage(to_qimage(image)))
            item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
            self.pixmap = item
            self.scene().setSceneRect(item.boundingRect())
            self.fit()
        else:
            self.scene().setSceneRect(QRectF())
        self.viewport().update()
        self.area_changed.emit()

    def fit(self):
        if self.pixmap is not None:
            self.fitView()

    def fitView(self):
        self.fitted = True
        self.fitInView(self.pixmap, Qt.AspectRatioMode.KeepAspectRatio)

    def zoom(self, factor):
        if self.pixmap is None:
            return
        scale = self.transform().m11() * factor
        if 0.02 <= scale <= 20:
            self.fitted = False
            self.scale(factor, factor)

    def highlight(self, box):
        """Show where a cell was read (x0, y0, x1, y1), scrolling to it."""
        self.mark = None
        if box is not None and self.pixmap is not None:
            x0, y0, x1, y1 = box
            self.mark = QRectF(QPointF(x0, y0), QPointF(x1, y1))
            if not self.fitted:
                self.ensureVisible(self.mark, 40, 40)
        self.viewport().update()

    def selected_area(self):
        """(x0, y0, x1, y1) inside the image, or None."""
        if self.area is None:
            return None
        rect = self.area.toAlignedRect()
        return rect.left(), rect.top(), rect.right() + 1, rect.bottom() + 1

    def clear_area(self):
        self.area = None
        self.viewport().update()
        self.area_changed.emit()

    # Painting

    def drawForeground(self, painter, rect):
        for shape, color, dashed in (
            (self.area, COLORS["primary"], True),
            (self.mark, COLORS["accent"], False),
        ):
            if shape is None:
                continue
            pen = QPen(QColor(color), 2)
            pen.setCosmetic(True)  # Same width at every zoom.
            if dashed:
                pen.setStyle(Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(shape)

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.pixmap is None:
            painter = QPainter(self.viewport())
            area = self.viewport().rect()
            size = 40
            icon = colored_icon(Icon.SCAN, COLORS["text_placeholder"])
            icon.paint(
                painter,
                (area.width() - size) // 2,
                area.height() // 2 - size - 24,
                size,
                size,
            )
            painter.setPen(QColor(COLORS["ink"]))
            painter.setFont(ui_font(weight=QFont.Weight.DemiBold))
            top = area.height() // 2 - 16
            painter.drawText(
                area.adjusted(0, top, 0, 0), Qt.AlignmentFlag.AlignHCenter, EMPTY_TITLE
            )
            painter.setPen(QColor(COLORS["text_secondary"]))
            painter.setFont(ui_font("fs_small"))
            painter.drawText(
                area.adjusted(0, top + 24, 0, 0), Qt.AlignmentFlag.AlignHCenter, EMPTY
            )
            painter.end()

    # Mouse and drop

    def wheelEvent(self, event):
        self.zoom(1.2 if event.angleDelta().y() > 0 else 1 / 1.2)
        event.accept()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.fitted:
            self.fit()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.pixmap is not None:
            self._start = self.mapToScene(event.position().toPoint())
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._start is not None:
            end = self.mapToScene(event.position().toPoint())
            bounds = self.pixmap.boundingRect()
            self.area = QRectF(self._start, end).normalized() & bounds
            self.viewport().update()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._start is not None:
            self._start = None
            # A click or a sliver clears the selection.
            if (
                self.area is not None
                and min(self.area.width(), self.area.height()) < 16
            ):
                self.area = None
            self.viewport().update()
            self.area_changed.emit()
        else:
            super().mouseReleaseEvent(event)

    def _dropped_file(self, event):
        urls = event.mimeData().urls()
        local = len(urls) == 1 and urls[0].isLocalFile()
        return urls[0].toLocalFile() if local else None

    def dragEnterEvent(self, event):
        if self.isEnabled() and self._dropped_file(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, event):
        path = self._dropped_file(event)
        if path:
            event.acceptProposedAction()
            self.dropped.emit(path)
