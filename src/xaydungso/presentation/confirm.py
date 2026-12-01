"""Confirmation box: only the card is shown; the app behind is lightly dimmed."""

from PyQt6.QtGui import QColor
from qfluentwidgets import MessageBox

from xaydungso.presentation.components import icon_label
from xaydungso.presentation.icons import Icon
from xaydungso.presentation.theme import COLORS, qss, style_button, ui_font

# Same type scale as CardDialog titles and body text.
TITLE = qss("QLabel { font-family: @font; font-size: @fs_heading; font-weight: 600; }")
BODY = qss("QLabel { font-family: @font; font-size: @fs_body; }")

# DESIGN.md "Level 4" modal veil: ink at ~30% instead of Fluent's light
# theme default (white 60%), which the app's white theme made fully opaque.
VEIL = QColor(41, 37, 36, 77)


class ConfirmBox(MessageBox):
    def __init__(self, title, content, parent, *, yes="Đồng ý", no="Hủy", danger=True):
        super().__init__(title, content, parent)
        # Keep Fluent's own look: skip the app-wide forced white restyling.
        self.setProperty("xdsStyled", True)
        self.setMaskColor(VEIL)
        self.titleLabel.setStyleSheet(TITLE)
        self.contentLabel.setStyleSheet(BODY)
        for button in (self.yesButton, self.cancelButton):
            button.setFont(ui_font())
        self.yesButton.setText(yes)
        self.cancelButton.setText(no)
        if danger:
            icon = icon_label(Icon.INFO, 24, self, COLORS["danger"])
            icon.setStyleSheet("background: transparent;")
            self.textLayout.insertWidget(0, icon)
            style_button(self.yesButton, "danger")
            # Fluent styles this button by name, which would outrank the variant.
            self.cancelButton.setObjectName("")
            style_button(self.cancelButton, "secondary")
            self.buttonLayout.removeWidget(self.cancelButton)
            self.buttonLayout.insertWidget(0, self.cancelButton, 1)
        # The safe choice gets keyboard focus.
        self.cancelButton.setFocus()
