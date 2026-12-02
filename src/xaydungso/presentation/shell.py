"""Window chrome from the approved design: tinted title bar/sidebar, badges."""

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QWidget
from qfluentwidgets import (
    InfoBadge,
    InfoBadgePosition,
    NavigationItemPosition,
    NavigationPushButton,
    NavigationWidget,
    setCustomStyleSheet,
)
from qfluentwidgets.common.icon import drawIcon
from qfluentwidgets.components.widgets.info_badge import InfoBadgeManager

from xaydungso.presentation.theme import COLORS, NAV_ITEM_HEIGHT, RADII, qss, ui_font

SUBTITLE = "Giải pháp chuyển đổi số"


def _tint(widget: QWidget, name: str):
    widget.setProperty("xdsStyled", True)
    widget.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    # An ID selector outranks Fluent's NavigationPanel[menu=...] rules; children
    # (e.g. scroll viewports) would otherwise take the app-wide white rule.
    widget.setObjectName(name)
    sheet = (
        "QWidget { background-color: transparent; }\n"
        f"#{name} {{ background-color: {COLORS['sidebar']}; border: none; }}"
    )
    widget.setStyleSheet(widget.styleSheet() + "\n" + sheet)
    # Fluent re-applies its own sheet to managed widgets; keep the tint appended.
    setCustomStyleSheet(widget, sheet, sheet)


def style_shell(window, name: str):
    """Apply the design's chrome to a FluentWindow (title bar, sidebar)."""
    title_bar = window.titleBar
    _tint(title_bar, "xdsTitleBar")
    title_bar.titleLabel.setText(f"{name} - {SUBTITLE}")
    title_bar.titleLabel.setStyleSheet(
        qss(
            "QLabel { background: transparent; color: @ink; font-family: @font;"
            " font-size: @fs_small; font-weight: 600; padding: 0 0 0 4px; }"
        )
    )
    # App logo before the title (set from the window icon by Fluent).
    title_bar.iconLabel.setPixmap(window.windowIcon().pixmap(18, 18))
    for button in (title_bar.minBtn, title_bar.maxBtn, title_bar.closeBtn):
        button.setNormalColor(QColor(COLORS["text_secondary"]))
        button.setHoverColor(QColor(COLORS["ink"]))
        button.setPressedColor(QColor(COLORS["ink"]))
        button.setNormalBackgroundColor(QColor(0, 0, 0, 0))
        button.setHoverBackgroundColor(QColor(COLORS["selected"]))
        button.setPressedBackgroundColor(QColor(COLORS["border"]))
    title_bar.closeBtn.setHoverColor(QColor(COLORS["on_primary"]))
    title_bar.closeBtn.setHoverBackgroundColor(QColor(COLORS["close_hover"]))
    title_bar.closeBtn.setPressedBackgroundColor(QColor(COLORS["close_pressed"]))

    # Rounded content panel: the pages sit on one sheet whose top-left corner
    # is rounded where it meets the tinted title bar and sidebar (window level,
    # pages stay transparent so nothing covers the corner or the border).
    content = window.stackedWidget
    content.setObjectName("xdsContent")
    content.setProperty("xdsStyled", True)
    content.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    sheet = qss(
        "#xdsContent { background-color: @bg; border: 1px solid @border_subtle;"
        " border-right: none; border-bottom: none;"
        " border-top-left-radius: @r_dialog; }"
        " #xdsContent QStackedWidget { background: transparent; border: none; }"
    )
    setCustomStyleSheet(content, sheet, sheet)

    navigation = window.navigationInterface
    _tint(navigation, "xdsNavigation")
    _tint(navigation.panel, "xdsNavigationPanel")
    navigation.panel.setReturnButtonVisible(False)
    # The selected item is a solid block: no sliding accent bar.
    navigation.panel.setIndicatorAnimationEnabled(False)
    # Keep the first item clear of the title bar that overlaps the panel.
    top = navigation.panel.topLayout
    top.insertSpacing(top.indexOf(navigation.panel.menuButton) + 1, 4)


class SolidNavItem(NavigationPushButton):
    """Sidebar item: solid primary block when selected (Fluent paints a bar)."""

    HEIGHT, ICON, RADIUS = NAV_ITEM_HEIGHT, 20, RADII["r_inner"]

    def __init__(self, icon, text, parent=None):
        super().__init__(icon, text, True, parent)
        self.setFixedSize(40, self.HEIGHT)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAccessibleName(text)

    def setCompacted(self, isCompacted):
        self.isCompacted = isCompacted
        self.setFixedSize(
            40 if isCompacted else NavigationWidget.EXPAND_WIDTH, self.HEIGHT
        )
        self.update()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.click()
        else:
            super().keyPressEvent(event)

    def colours(self):
        """(background or None, icon, text) token names for the current state."""
        if self.isPressed:
            return "primary_pressed", "on_primary", "on_primary"
        if self.isSelected:
            return "primary", "on_primary", "on_primary"
        return "hover" if self.isEnter else None, "text_secondary", "ink"

    def paintEvent(self, event):
        background, icon, text = self.colours()
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        rect = QRectF(self.rect())
        painter.setPen(Qt.PenStyle.NoPen)
        if background:
            painter.setBrush(QColor(COLORS[background]))
            painter.drawRoundedRect(rect, self.RADIUS, self.RADIUS)
        if self.hasFocus():
            painter.setPen(QPen(QColor(COLORS["accent"]), 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(
                rect.adjusted(1, 1, -1, -1), self.RADIUS - 1, self.RADIUS - 1
            )
        left = (40 - self.ICON) / 2 if self.isCompacted else 12
        top = (self.height() - self.ICON) / 2
        drawIcon(
            self._icon.icon(color=COLORS[icon]),
            painter,
            QRectF(left, top, self.ICON, self.ICON),
        )
        if not self.isCompacted:
            weight = painter.font().Weight
            painter.setFont(
                ui_font(weight=weight.DemiBold if self.isSelected else weight.Normal)
            )
            painter.setPen(QColor(COLORS[text]))
            start = 12 + self.ICON + 12
            painter.drawText(
                QRectF(start, 0, self.width() - start - 8, self.height()),
                Qt.AlignmentFlag.AlignVCenter,
                self._text,
            )
        painter.end()


def nav_group(window, text, position=NavigationItemPosition.TOP):
    """Small uppercase group label in the sidebar; Fluent hides it when folded."""
    header = window.navigationInterface.addItemHeader(text.upper(), position)
    header.lightTextColor = QColor(COLORS["text_muted"])
    header.setFont(ui_font("fs_tiny", QFont.Weight.DemiBold))
    return header


class CountBadge(InfoBadge):
    """Never shown for zero, whatever Fluent does when the sidebar folds."""

    def setVisible(self, visible):
        super().setVisible(visible and self.text() != "0")


def nav_badge(window, page, alert=False):
    """Count badge on a sidebar item; hidden while the count is zero."""
    target = window.navigationInterface.widget(page.objectName())
    # Visible on the solid selected item too.
    color = QColor(COLORS["danger" if alert else "accent"])
    badge = CountBadge("0", window.navigationInterface)
    badge.setCustomBackgroundColor(color, color)
    badge.manager = InfoBadgeManager.make(
        InfoBadgePosition.NAVIGATION_ITEM, target, badge
    )
    badge.hide()
    return badge


def set_badge(badge, count):
    badge.setText(str(count))
    badge.adjustSize()
    badge.move(badge.manager.position())
    badge.setVisible(count > 0)
