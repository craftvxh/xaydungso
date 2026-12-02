"""One fixed white surface / black text theme for native and Fluent widgets."""

import re
import weakref

from PyQt6 import sip
from PyQt6.QtCore import QEvent, QObject, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPalette
from PyQt6.QtWidgets import QApplication, QWidget
from qfluentwidgets import (
    ComboBox,
    LineEdit,
    PlainTextEdit,
    PrimaryPushButton,
    PushButton,
    ScrollBar,
    TextEdit,
    Theme,
    ToolButton,
    TransparentPushButton,
    TransparentToolButton,
    qconfig,
    setCustomStyleSheet,
    setTheme,
    setThemeColor,
)


def white_palette() -> QPalette:
    palette = QPalette()
    for group in (
        QPalette.ColorGroup.Active,
        QPalette.ColorGroup.Inactive,
        QPalette.ColorGroup.Disabled,
    ):
        for role in (
            QPalette.ColorRole.Window,
            QPalette.ColorRole.Base,
            QPalette.ColorRole.AlternateBase,
            QPalette.ColorRole.Button,
            QPalette.ColorRole.ToolTipBase,
            QPalette.ColorRole.Highlight,
        ):
            palette.setColor(group, role, QColor("#ffffff"))
        for role in (
            QPalette.ColorRole.WindowText,
            QPalette.ColorRole.Text,
            QPalette.ColorRole.ButtonText,
            QPalette.ColorRole.ToolTipText,
            QPalette.ColorRole.PlaceholderText,
            QPalette.ColorRole.HighlightedText,
            QPalette.ColorRole.Link,
            QPalette.ColorRole.LinkVisited,
        ):
            palette.setColor(group, role, QColor("#000000"))
    return palette


# "Architect Sand" palette (stone and sand, brick accent). The base surface
# stays white with near-black text; tints only mark headers, panes and badges.
COLORS = {
    "primary": "#44403c",
    "primary_hover": "#57534e",
    "primary_pressed": "#292524",
    "on_primary": "#ffffff",
    "accent": "#b45309",
    "accent_hover": "#92400e",
    "bg": "#faf8f5",
    "sidebar": "#f0ebe3",
    "surface": "#ffffff",
    "ink": "#292524",
    "text_secondary": "#57534e",
    "text_muted": "#78716c",
    "text_placeholder": "#a8a29e",
    "border": "#d6cec3",
    "border_subtle": "#e7e1d8",
    "table_header": "#f7f3ed",
    "hover": "#e7e1d8",
    "selected": "#e3dace",
    "disabled_bg": "#e7e5e4",
    "disabled_text": "#78716c",
    "success": "#15803d",
    "success_surface": "#dcfce7",
    "warning": "#b45309",
    "warning_surface": "#fef3c7",
    "danger": "#b91c1c",
    "danger_hover": "#991b1b",
    "danger_pressed": "#7f1d1d",
    "danger_surface": "#fee2e2",
    "info": "#2563eb",
    "info_surface": "#dbeafe",
    "close_hover": "#ba1a1a",
    "close_pressed": "#93000a",
}
# Meaning -> (foreground, tinted background) token names.
TONES = {
    "": ("primary", "sidebar"),
    "neutral": ("text_secondary", "sidebar"),
    "success": ("success", "success_surface"),
    "warning": ("warning", "warning_surface"),
    "danger": ("danger", "danger_surface"),
    "info": ("info", "info_surface"),
}
# Logical pixels on an 8-point grid. Pages and components take every margin,
# padding and spacing from SPACE (or the named values below), never a literal.
SPACE = {"xs": 4, "s": 8, "ms": 12, "m": 16, "l": 24, "xl": 32}
CONTROL_HEIGHT = 36  # Buttons, inputs, combo boxes, toolbar items.
NAV_ITEM_HEIGHT = 40
ROW_HEIGHT, HEADER_HEIGHT = 44, 40  # Table rows / table header.
PAGE_PADDING = SPACE["l"]
PAGE_MARGINS = (PAGE_PADDING,) * 4  # Every page (left, top, right, bottom).
PAGE_SPACING = SPACE["m"]  # Header, toolbar, workspace and footer of a page.
PANEL_GAP = SPACE["m"]  # Between cards and panels.
PANEL_PADDING = SPACE["m"]  # Inside cards and panels.
PANEL_SPACING = SPACE["ms"]  # Between blocks inside a panel.
ITEM_SPACING = SPACE["s"]  # Icon to label, button to button.
SPLITTER_WIDTH = PANEL_GAP  # Same gap as between other panels.
DETAIL_WIDTH = 380  # Slide-over detail panel of Quản lý hồ sơ.

# Typography: change the families here to restyle the whole app. One type
# scale (px) for every page and dialog; QSS uses the @fs_* / @font / @mono
# tokens, Python code uses ui_font() / mono_font().
FONT_FAMILIES = ["Segoe UI", "Microsoft YaHei"]
MONO_FAMILIES = ["Consolas", "Courier New"]
TYPE = {
    "fs_page": "22px",  # Page titles.
    "fs_heading": "16px",  # Dialog, panel and section titles.
    "fs_card": "14px",  # Card titles (medium weight).
    "fs_stat": "28px",  # Big numbers on metric cards.
    "fs_body": "13px",  # Labels, table cells, buttons, inputs.
    "fs_small": "12px",  # Muted notes, captions, footers.
    "fs_tiny": "11px",  # Chips, badges, uppercase group labels.
    "fs_mono": "12px",  # Record codes and date-times.
    "font": ", ".join(f'"{name}"' for name in FONT_FAMILIES),
    "mono": ", ".join(f'"{name}"' for name in MONO_FAMILIES),
}
# Corner radii (QSS @r_* tokens; RADII[...] in painted code). A part drawn
# inside a 1px border uses the "_in" value so its corner follows the border.
RADII = {
    "r_dialog": 12,  # Dialog cards, the content panel's top-left corner.
    "r_dialog_in": 11,
    "r_panel": 10,  # Every page-level card: panels, tables, toolbars, stats.
    "r_panel_in": 9,  # Header/footer strips inside a panel.
    "r_inner": 8,  # Tiles and boxes inside a panel, sidebar items.
    "r_control": 6,  # Buttons, inputs, tooltips.
    "r_small": 4,  # Check boxes, tiny tags.
}
TOKENS = {**COLORS, **TYPE, **{name: f"{value}px" for name, value in RADII.items()}}


def _px(token: str) -> int:
    return int(TYPE[token].removesuffix("px"))


def ui_font(token="fs_body", weight=QFont.Weight.Normal) -> QFont:
    font = QFont()
    font.setFamilies(FONT_FAMILIES)
    font.setPixelSize(_px(token))
    font.setWeight(weight)
    return font


def mono_font(token="fs_mono", weight=QFont.Weight.Normal) -> QFont:
    font = ui_font(token, weight)
    font.setFamilies(MONO_FAMILIES)
    return font


def _in_styled(widget) -> bool:
    """Widgets inside a styled container keep that container's accent QSS."""
    while widget is not None:
        if widget.property("xdsStyled"):
            return True
        widget = widget.parentWidget()
    return False


def qss(text: str) -> str:
    """Replace @token names with COLORS/TYPE values (longest names first)."""
    for name in sorted(TOKENS, key=len, reverse=True):
        text = text.replace(f"@{name}", TOKENS[name])
    return text


def styled(widget, sheet: str):
    """Opt a container (and its children) out of the forced white sheet."""
    widget.setProperty("xdsStyled", True)
    # One family for everything inside and the body size for Fluent controls
    # (their own default is 14px). Labels get sizes from each page's QLabel
    # rules: a nested container's sheet beats its parent's, so no catch-all
    # label size here. [mono="true"] marks record codes and date-times.
    widget.setStyleSheet(
        qss(
            "* { font-family: @font; }\n"
            "QAbstractButton, QLineEdit, QTextEdit, QPlainTextEdit,"
            " QAbstractSpinBox, QComboBox { font-size: @fs_body; }\n"
            '*[mono="true"] { font-family: @mono; }\n' + sheet
        )
    )
    return widget


def set_mono(widget):
    """Render a widget's text in the monospace family (codes, date-times)."""
    widget.setProperty("mono", True)
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    return widget


BUTTONS = {
    # variant: normal, hover, pressed (background), text, border
    "primary": ("primary", "primary_hover", "primary_pressed", "on_primary", ""),
    "secondary": ("surface", "table_header", "hover", "ink", "border"),
    # Outlined: no fill, a thin border (every plain/transparent button in the pages).
    "tertiary": ("", "hover", "selected", "ink", "border"),
    # No fill, no border: only the dialog close (X) button.
    "ghost": ("", "hover", "selected", "ink", ""),
    "accent": ("accent", "accent_hover", "accent_hover", "on_primary", ""),
    "danger": ("danger", "danger_hover", "danger_pressed", "on_primary", ""),
    "soft": ("danger_surface", "danger_surface", "danger_surface", "danger", ""),
}


def button_sheet(kind, variant):
    """QSS of one variant for a Fluent button class (same selector as Fluent's)."""

    def colour(token):
        return COLORS[token] if token else "transparent"

    normal, hover, pressed, text, border = BUTTONS[variant]
    outline = variant in ("tertiary", "ghost")
    disabled = "transparent" if outline else COLORS["disabled_bg"]
    disabled_border = COLORS["border_subtle"] if variant == "tertiary" else disabled
    hover_border = COLORS["danger"] if variant == "soft" else colour(border or hover)
    return qss(
        f"{kind} {{ background: {colour(normal)}; color: {colour(text)};"
        f" border: 1px solid {colour(border or normal)}; border-radius: @r_control; }}"
        f" {kind}:hover {{ background: {colour(hover)}; color: {colour(text)};"
        f" border: 1px solid {hover_border}; }}"
        f" {kind}:focus {{ border: 1px solid @accent; }}"
        f" {kind}:pressed {{ background: {colour(pressed)}; color: {colour(text)};"
        f" border: 1px solid {colour(border or pressed)}; }}"
        f" {kind}:disabled {{ background: {disabled}; color: @disabled_text;"
        f" border: 1px solid {disabled_border}; }}"
    )


def style_button(button, variant, *, compact=False):
    """Give a Fluent button one of the design variants; compact: inside a table."""
    button.setProperty("xdsStyled", True)
    button.setProperty("variant", variant)
    sheet = button_sheet(type(button).__name__, variant)
    setCustomStyleSheet(button, sheet, sheet)
    if compact:
        button.setFixedHeight(28)
    else:
        button.setMinimumHeight(CONTROL_HEIGHT)
    return button


def input_sheet(kind):
    return qss(
        f"{kind} {{ background: @surface; color: @ink; border: 1px solid @border;"
        " border-radius: @r_control; placeholder-text-color: @text_placeholder;"
        " selection-background-color: @selected; selection-color: @ink; }"
        f" {kind}:hover {{ background: @surface; border: 1px solid @text_placeholder; }}"
        f' {kind}[readOnly="true"] {{ background: @table_header; color: @text_secondary; }}'
        f" {kind}:focus {{ background: @surface; border: 1px solid @accent; }}"
        f" {kind}:disabled {{ background: @disabled_bg; color: @disabled_text;"
        " border: 1px solid @border_subtle; }"
        f' {kind}[wrong="true"], {kind}[wrong="true"]:hover,'
        f' {kind}[wrong="true"]:focus {{ border: 1px solid @danger; }}'
    )


def style_controls(root):
    """Give every Fluent button and input under a page or dialog its design style.

    Buttons that already have a variant (danger, soft, compact…) keep it.
    """
    kinds = ((PrimaryPushButton, "primary"), (TransparentPushButton, "tertiary"))
    for button in root.findChildren(PushButton):
        if not button.property("variant"):
            kind = next((v for k, v in kinds if isinstance(button, k)), "secondary")
            style_button(button, kind)
    for button in root.findChildren(ToolButton):
        if type(button) in (ToolButton, TransparentToolButton):
            transparent = type(button) is TransparentToolButton
            if not button.property("variant"):
                style_button(button, "tertiary" if transparent else "secondary")
    for kind in (LineEdit, ComboBox, TextEdit, PlainTextEdit):
        for edit in root.findChildren(kind):
            sheet = input_sheet(type(edit).__name__)
            setCustomStyleSheet(edit, sheet, sheet)
            if kind is LineEdit:
                edit.setFixedHeight(CONTROL_HEIGHT)
            elif kind is ComboBox:
                edit.setMinimumHeight(CONTROL_HEIGHT)
    for bar in root.findChildren(ScrollBar):
        bar.setHandleColor(QColor(COLORS["text_placeholder"]), QColor(COLORS["border"]))
    return root


def refresh_style(widget, **properties):
    """Set dynamic properties and re-evaluate the QSS that depends on them."""
    for name, value in properties.items():
        widget.setProperty(name, value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    return widget


SPLITTER = """
QSplitter { background: transparent; }
QSplitter::handle { background: transparent; border-radius: 3px; }
QSplitter::handle:hover { background: @border; }
QSplitter::handle:pressed { background: @accent; }
"""


class WhiteTheme(QObject):
    def eventFilter(self, widget, event):
        if event.type() == QEvent.Type.Polish and isinstance(widget, QWidget):
            if not widget.property("xdsWhiteThemeQueued"):
                widget.setProperty("xdsWhiteThemeQueued", True)
                reference = weakref.ref(widget)
                QTimer.singleShot(0, lambda: self.apply(reference))
        return super().eventFilter(widget, event)

    def apply(self, reference):
        widget = reference()
        if widget is None or sip.isdeleted(widget) or _in_styled(widget):
            return
        widget.setPalette(white_palette())
        if not widget.property("xdsWhiteTheme"):
            widget.setProperty("xdsWhiteTheme", True)
            name = widget.objectName()
            selector = (
                f"QWidget#{name}"
                if re.fullmatch(r"[A-Za-z_][A-Za-z_0-9-]*", name)
                else 'QWidget[xdsWhiteTheme="true"][xdsWhiteTheme="true"][xdsWhiteTheme="true"]'
            )
            states = ", ".join(
                selector + state
                for state in (
                    "",
                    ":hover",
                    ":pressed",
                    ":checked",
                    ":disabled",
                    ":focus",
                    ":selected",
                )
            )
            # Append after Fluent's own sheet so buttons/dialogs cannot restore
            # white text or tinted backgrounds over the application palette.
            widget.setStyleSheet(
                widget.styleSheet()
                + f"""
{states} {{
background-color: #ffffff;
color: #000000;
placeholder-text-color: #000000;
selection-background-color: #ffffff;
selection-color: #000000;
}}
{selector}::section, {selector}::item, {selector}::item:selected {{
background-color: #ffffff;
color: #000000;
}}
{selector}:focus {{ border-color: #000000; }}
"""
            )


def configure_theme(app: QApplication) -> None:
    app.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs, True)
    app.setStyle("Fusion")
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    setTheme(Theme.LIGHT, save=False)
    # Brick accent: nav indicator, input focus and progress.
    setThemeColor(QColor(COLORS["accent"]), save=False)
    qconfig.set(qconfig.fontFamilies, FONT_FAMILIES, save=False)
    app.setPalette(white_palette())
    app.setStyleSheet(
        "QWidget { background-color: #ffffff; color: #000000; }"
        + qss(
            " QToolTip { background-color: @surface; color: @ink; font-family: @font;"
            " font-size: @fs_small; border: 1px solid @border; border-radius: @r_control;"
            " padding: 4px 8px; }"
        )
    )
    app.white_theme = WhiteTheme(app)
    app.installEventFilter(app.white_theme)
