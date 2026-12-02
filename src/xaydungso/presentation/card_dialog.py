"""Frameless rounded dialog frame shared by the Stitch-style editors."""

from PyQt6.QtCore import QPoint, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsPixmapItem,
    QGraphicsScene,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    PrimaryPushButton,
    PushButton,
    ScrollArea,
    TransparentToolButton,
)

from xaydungso.presentation.components import icon_label
from xaydungso.presentation.forms import SavingDialog
from xaydungso.presentation.icons import Icon
from xaydungso.presentation.motion import fade_in_window
from xaydungso.presentation.theme import (
    COLORS,
    RADII,
    style_button,
    style_controls,
    styled,
)

FRAME_SHEET = """
QFrame#dialogCard { background: @surface; border: 1px solid @border_subtle;
    border-radius: @r_dialog; }
QFrame#dialogHeader { background: @surface; border: none;
    border-bottom: 1px solid @border_subtle; border-top-left-radius: @r_dialog_in;
    border-top-right-radius: @r_dialog_in; }
QFrame#dialogFooter { background: @surface; border: none;
    border-top: 1px solid @border_subtle; border-bottom-left-radius: @r_dialog_in;
    border-bottom-right-radius: @r_dialog_in; }
QWidget#dialogBody, QScrollArea { background: transparent; border: none; }
QLabel { background: transparent; color: @ink; font-size: @fs_body; }
QLabel#dialogTitle { font-size: @fs_heading; font-weight: 600; }
QLabel#dialogSubtitle { color: @text_secondary; font-size: @fs_small; }
QLabel#dialogIcon { background: @primary; border-radius: @r_control; }
QLabel#formError { color: @danger; font-size: @fs_small; }
"""
MARGIN = 16  # Transparent margin around the card for its shadow.
SHADOW = (32, 6, (41, 37, 36, 60))  # Blur radius, y offset, RGBA.


def shadow_pixmap(size, card, ratio=1.0):
    """The card's drop shadow rendered once into a pixmap.

    A QGraphicsDropShadowEffect on the card itself re-renders and blurs the
    whole card whenever any child repaints (caret blink, each key press):
    ~10 ms per repaint instead of ~0.6 ms.
    """
    blur, offset, rgba = SHADOW
    shape = QPixmap(size * ratio)
    shape.setDevicePixelRatio(ratio)
    shape.fill(Qt.GlobalColor.transparent)
    painter = QPainter(shape)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(COLORS["surface"]))
    radius = RADII["r_dialog"]
    painter.drawRoundedRect(QRectF(card), radius, radius)
    painter.end()
    scene = QGraphicsScene()
    item = QGraphicsPixmapItem(shape)
    effect = QGraphicsDropShadowEffect()
    effect.setBlurRadius(blur)
    effect.setOffset(0, offset)
    effect.setColor(QColor(*rgba))
    item.setGraphicsEffect(effect)
    scene.addItem(item)
    result = QPixmap(size * ratio)
    result.setDevicePixelRatio(ratio)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    area = QRectF(0, 0, size.width(), size.height())
    scene.render(painter, area, area)
    painter.end()
    return result


class CardDialog(SavingDialog):
    """Header (icon, title, subtitle, close), scrolling body, footer buttons."""

    def __init__(
        self,
        title,
        icon,
        *,
        subtitle="",
        save_text="Lưu",
        cancel_text="Hủy",
        size=(900, 780),
        sheet="",
        parent=None,
    ):
        super().__init__(parent)
        self.saving = False
        self._drag = None
        self.setWindowTitle(title)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        styled(self, FRAME_SHEET + sheet)
        self.resize(*size)

        shell = QVBoxLayout(self)
        shell.setContentsMargins(MARGIN, MARGIN, MARGIN, MARGIN)
        card = QFrame(self)
        card.setObjectName("dialogCard")
        self.card = card
        self._shadow = None  # (size, pixmap), drawn in paintEvent.
        shell.addWidget(card)
        outer = QVBoxLayout(card)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.header = QFrame(card)
        self.header.setObjectName("dialogHeader")
        header = QHBoxLayout(self.header)
        header.setContentsMargins(24, 14, 16, 14)
        header.setSpacing(12)
        badge = icon_label(icon, 16, self.header, COLORS["on_primary"])
        badge.setObjectName("dialogIcon")
        badge.setFixedSize(32, 32)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        titles = QVBoxLayout()
        titles.setSpacing(0)
        heading = QLabel(title, self.header)
        heading.setObjectName("dialogTitle")
        titles.addWidget(heading)
        if subtitle:
            caption = QLabel(subtitle, self.header)
            caption.setObjectName("dialogSubtitle")
            titles.addWidget(caption)
        self.close_button = TransparentToolButton(Icon.CLOSE, self.header)
        self.close_button.setIconSize(QSize(12, 12))
        self.close_button.setToolTip("Đóng")
        style_button(self.close_button, "ghost", compact=True)
        # Esc closes too; the first input gets the initial focus instead.
        self.close_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.close_button.clicked.connect(self.reject)
        header.addWidget(badge)
        header.addLayout(titles)
        header.addStretch()
        header.addWidget(self.close_button)
        outer.addWidget(self.header)

        scroll = ScrollArea(card)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("dialogBody")
        self.body = QVBoxLayout(body)
        self.body.setContentsMargins(24, 24, 24, 24)
        self.body.setSpacing(12)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)

        footer = QFrame(card)
        footer.setObjectName("dialogFooter")
        self.footer = QHBoxLayout(footer)
        self.footer.setContentsMargins(24, 12, 24, 12)
        self.footer.setSpacing(8)
        self.footer_left = QVBoxLayout()
        self.footer_left.setSpacing(2)
        self.error = QLabel(footer)
        self.error.setObjectName("formError")
        self.error.setWordWrap(True)
        self.footer_left.addWidget(self.error)
        self.cancel_button = PushButton(cancel_text, footer)
        style_button(self.cancel_button, "secondary")
        self.cancel_button.setMinimumWidth(90)
        self.save_button = PrimaryPushButton(save_text, footer)
        style_button(self.save_button, "primary")
        self.save_button.setMinimumSize(110, 36)
        self.cancel_button.clicked.connect(self.reject)
        self.save_button.clicked.connect(self._submit)
        self.footer.addLayout(self.footer_left, 1)
        self.footer.addWidget(self.cancel_button)
        self.footer.addWidget(self.save_button)
        outer.addWidget(footer)

    # Frameless window behaviour ---------------------------------------------------

    def paintEvent(self, event):
        size, ratio = self.size(), self.devicePixelRatioF()
        if self._shadow is None or self._shadow[0] != (size, ratio):
            pixmap = shadow_pixmap(size, self.card.geometry(), ratio)
            self._shadow = ((size, ratio), pixmap)
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._shadow[1])
        painter.end()
        super().paintEvent(event)

    def mousePressEvent(self, event):
        area = self.header.geometry().translated(MARGIN, MARGIN)
        if area.contains(event.position().toPoint()):
            self._drag = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag = None
        super().mouseReleaseEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        # The subclass has built its body by now.
        style_controls(self)
        parent = self.parentWidget()
        if parent is not None:
            centre = parent.frameGeometry().center()
            self.move(centre - QPoint(self.width() // 2, self.height() // 2))
        fade_in_window(self)
