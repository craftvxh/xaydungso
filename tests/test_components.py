"""Design system v2.0: tokens, variants and the shared components."""

import re
from pathlib import Path

from test_foundation import run_python

PRESENTATION = Path(__file__).parents[1] / "src" / "xaydungso" / "presentation"

SETUP = """
from PyQt6 import sip
from PyQt6.QtCore import QEvent, QPoint, Qt
from PyQt6.QtGui import QColor
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QVBoxLayout, QWidget
from xaydungso.presentation.icons import Icon
from xaydungso.presentation.theme import BUTTONS, COLORS, TONES, configure_theme

app = QApplication([])
configure_theme(app)
left = Qt.MouseButton.LeftButton
"""


def test_colours_are_declared_only_in_the_theme():
    """Pages name tokens; a colour typed elsewhere would escape the palette."""
    from xaydungso.presentation.theme import BUTTONS, COLORS, TOKENS, TONES

    for path in PRESENTATION.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        if path.name != "theme.py":
            assert not re.findall(r"#[0-9a-fA-F]{6}\b", text), path.name
        used = set(re.findall(r"(?<![\w.])@([a-z_]+)(?=[\s;,\"'}])", text))
        used -= {"dataclass", "classmethod", "staticmethod", "property", "token"}
        assert used <= set(TOKENS), (path.name, used - set(TOKENS))
        named = set(re.findall(r"COLORS\[['\"](\w+)['\"]\]", text))
        assert named <= set(COLORS), (path.name, named - set(COLORS))
    for pair in TONES.values():
        assert set(pair) <= set(COLORS)
    for tokens in BUTTONS.values():
        assert set(tokens) - {""} <= set(COLORS)


def test_sidebar_item_is_a_solid_block_with_keyboard_and_states():
    run_python(
        SETUP
        + """
from xaydungso.presentation.shell import SolidNavItem

host = QWidget()
item = SolidNavItem(Icon.FOLDER, 'Quản lý hồ sơ', host)
host.resize(260, 80)
host.show()
corner = lambda: item.grab().toImage().pixelColor(item.width() - 12, 8).name()
item.setCompacted(False)
assert item.height() == 40 and item.width() > 40
assert item.colours() == (None, 'text_secondary', 'ink')
item.isEnter = True
assert corner() == COLORS['hover']
item.setSelected(True)
assert item.colours() == ('primary', 'on_primary', 'on_primary')
assert corner() == COLORS['primary']
item.isPressed = True
assert corner() == COLORS['primary_pressed']
item.isPressed = False
item.setCompacted(True)
assert (item.width(), item.height()) == (40, 40)
clicks = []
item.clicked.connect(clicks.append)
QTest.keyClick(item, Qt.Key.Key_Return)
QTest.keyClick(item, Qt.Key.Key_Space)
QTest.mouseClick(item, left)
assert len(clicks) == 3
assert item.focusPolicy() == Qt.FocusPolicy.TabFocus
sip.delete(host)
"""
    )


def test_main_window_sidebar_routes_badges_and_folding():
    run_python(
        """
        from PyQt6.QtTest import QTest
        from PyQt6.QtWidgets import QApplication
        from xaydungso import app as application
        from xaydungso.presentation.main_window import MainWindow
        from xaydungso.presentation.shell import SolidNavItem, set_badge

        def check(window):
            del MainWindow.show
            window.show()
            QTest.qWait(200)
            nav = window.navigationInterface
            pages = [window.dashboard_page, window.records_page,
                     window.reminders_page, window.coordinates_page,
                     window.calculator_page, window.settings_page]
            items = [nav.widget(p.objectName()) for p in pages]
            assert [i.text() for i in items] == [
                'Tổng quan', 'Quản lý hồ sơ', 'Nhắc nhở', 'Trích xuất tọa độ',
                'Tính toán', 'Cài đặt']
            for page, item in zip(pages, items):
                assert isinstance(item, SolidNavItem)
                assert item.toolTip() == item.text()
                item.click()
                QTest.qWait(20)
                assert window.stackedWidget.currentWidget() is page
                assert [i for i in items if i.isSelected] == [item]
            # The title bar overlaps the panel: the first item must clear it.
            top = items[0].mapTo(window, items[0].rect().topLeft()).y()
            assert top >= window.titleBar.geometry().bottom()
            set_badge(window.records_badge, 5)
            set_badge(window.reminders_badge, 0)
            nav.panel.collapse()
            QTest.qWait(400)
            assert all(i.isCompacted for i in items)
            assert window.records_badge.isVisible()
            assert not window.reminders_badge.isVisible()  # Never shows a zero.
            nav.panel.expand()
            QTest.qWait(400)
            assert not any(i.isCompacted for i in items)
            assert not window.reminders_badge.isVisible()
            while window.runner.busy or window.coordinates_page.runner.busy:
                QTest.qWait(5)
            window.quit_app()

        MainWindow.show = check
        QApplication.exec = lambda *_: 0
        assert application.main() == 0
        """
    )


def test_button_variants_and_shared_inputs():
    run_python(
        SETUP
        + """
from qfluentwidgets import (LineEdit, PrimaryPushButton, PushButton, SearchLineEdit,
                            ToolButton, TransparentPushButton)
from xaydungso.presentation.theme import refresh_style, style_button, style_controls, styled

page = styled(QWidget(), 'QWidget { background: #ffffff; }')
box = QVBoxLayout(page)
primary, secondary = PrimaryPushButton('Lưu', page), PushButton('Hủy', page)
tertiary, soft = TransparentPushButton('Bỏ', page), PushButton('Xóa', page)
danger, accent = PrimaryPushButton('Xóa', page), PrimaryPushButton('Mở', page)
tool, edit, search = ToolButton(Icon.SYNC, page), LineEdit(page), SearchLineEdit(page)
small = PushButton('Chi tiết', page)
for widget in (primary, secondary, tertiary, soft, danger, accent, tool, edit, search,
               small):
    box.addWidget(widget)
style_button(soft, 'soft')
style_button(danger, 'danger')
style_button(accent, 'accent')
style_button(small, 'secondary', compact=True)
style_controls(page)
page.show()
QTest.qWait(50)
app.processEvents()
variants = [b.property('variant') for b in
            (primary, secondary, tertiary, soft, danger, accent, tool, small)]
assert variants == ['primary', 'secondary', 'tertiary', 'soft', 'danger', 'accent',
                    'secondary', 'secondary']  # Chosen variants are kept.


def fill(widget):
    return widget.grab().toImage().pixelColor(6, widget.height() // 2).name()


secondary.setFocus()
assert fill(primary) == COLORS['primary'], fill(primary)
assert fill(danger) == COLORS['danger']
assert fill(accent) == COLORS['accent']
assert fill(soft) == COLORS['danger_surface']
assert fill(secondary) == COLORS['surface']
primary.setEnabled(False)
assert fill(primary) == COLORS['disabled_bg']
assert all(w.height() >= 36 for w in (primary, secondary, tertiary, soft, edit, search))
assert small.height() == 28


def border(widget):
    return widget.grab().toImage().pixelColor(widget.width() // 2, 0).name()


assert border(edit) == COLORS['border']
refresh_style(edit, wrong=True)
assert border(edit) == COLORS['danger']
refresh_style(edit, wrong=False)
assert border(edit) == COLORS['border']
sip.delete(page)
"""
    )


def test_chips_dots_cards_and_empty_state():
    run_python(
        SETUP
        + """
from xaydungso.domain.records import RecordStatus
from xaydungso.presentation.components import (DotStatus, EmptyState, OutlineChip,
                                               PageHeader, StatCard)
from xaydungso.presentation.record_widgets import status_badge

for status, tone in ((RecordStatus.INCOMPLETE, 'warning'),
                     (RecordStatus.COMPLETE, 'success')):
    chip = status_badge(status)
    assert chip.text() == status.value and chip.tone == tone and chip.height() == 24
    chip.show()
    image = chip.grab().toImage()
    assert image.pixelColor(chip.width() // 2, 0).name() == COLORS[tone]  # Outline.
    sip.delete(chip)

dot = DotStatus('Đã kết nối', 'success')
dot.show()
image = dot.grab().toImage()
assert image.pixelColor(4, dot.height() // 2).name() == COLORS['success']
dot.set('Đã dừng', 'neutral')
assert (dot.text(), dot.tone) == ('Đã dừng', 'neutral')
sip.delete(dot)

card = StatCard('Quá hạn', Icon.INFO, 'danger', note=True)
assert card.value.text() == '—' and not card.chip.isVisible()
card.resize(260, 170)
card.show()
image = card.grab().toImage()
# White card; only the icon tile is tinted.
assert image.pixelColor(card.width() - 20, 20).name() == COLORS['surface']
assert image.pixelColor(22, 20).name() == COLORS['danger_surface']
height = card.sizeHint().height()
card.chip.set('Cần xử lý ngay', 'danger')
card.chip.show()
assert card.sizeHint().height() == height  # The row of cards does not jump.
sip.delete(card)

header = PageHeader('Tổng quan', Icon.HOME, 'Mô tả')
assert header.minimumHeight() == 64 and header.title.text() == 'Tổng quan'
sip.delete(header)

empty = EmptyState()
assert not empty.isVisible()
empty.show_state(Icon.FOLDER, '', 'Chưa có hồ sơ', 'Chọn Thêm hồ sơ.')
assert empty.isVisible() and empty.title.text() == 'Chưa có hồ sơ'
empty.clear()
assert not empty.isVisible() and empty.title.text() == ''
sip.delete(empty)
"""
    )


def test_minimal_table_has_row_and_column_lines_and_a_solid_selection():
    run_python(
        SETUP
        + """
from PyQt6.QtWidgets import QAbstractItemView, QTableWidgetItem
from qfluentwidgets import TableWidget
from xaydungso.presentation.components import minimal_table
from xaydungso.presentation.theme import styled

host = styled(QWidget(), 'QWidget { background: #ffffff; }')
box = QVBoxLayout(host)
table = TableWidget(host)
box.addWidget(table)
table.setColumnCount(3)
table.setRowCount(4)
table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
minimal_table(table)
for row in range(4):
    for column in range(3):
        table.setItem(row, column, QTableWidgetItem(''))
host.resize(400, 300)
host.show()
QTest.qWait(50)
assert not table.showGrid() and not table.alternatingRowColors()
assert table.horizontalHeader().height() == 40 and table.rowHeight(0) == 44
image = table.viewport().grab().toImage()
edge = table.columnViewportPosition(1)
line = COLORS['border_subtle']
assert image.pixelColor(edge - 1, 22).name() == line  # Column line.
assert image.pixelColor(edge - 3, 22).name() == COLORS['surface']
assert image.pixelColor(edge + 2, 22).name() == COLORS['surface']
last = table.columnViewportPosition(2) + table.columnWidth(2) - 1
assert image.pixelColor(last, 22).name() == COLORS['surface']  # None at the end.
assert image.pixelColor(edge, 43).name() == line
table.setColumnHidden(2, True)
QTest.qWait(20)
image = table.viewport().grab().toImage()
end = table.columnViewportPosition(1) + table.columnWidth(1) - 1
assert image.pixelColor(end, 22).name() == COLORS['surface']  # Last visible.
table.setColumnHidden(2, False)
QTest.qWait(20)
table.selectRow(1)
QTest.qWait(20)
image = table.viewport().grab().toImage()
assert image.pixelColor(edge, 44 + 22).name() == COLORS['selected']
assert image.pixelColor(edge, 22).name() == COLORS['surface']
sip.delete(host)
"""
    )


def test_pager_marks_hidden_pages_and_filter_shows_the_choice():
    run_python(
        SETUP
        + """
from xaydungso.presentation.record_widgets import Pager, StatusFilter

pager = Pager()


def labels():
    layout = pager.numbers
    return [layout.itemAt(i).widget().text() for i in range(layout.count())]


pager.set(0, 1)
assert labels() == ['1'] and not pager.next.isEnabled()
pager.set(0, 9)
assert labels() == ['1', '2', '3', '4', '5', '…'] and not pager.previous.isEnabled()
pager.set(4, 9)
assert labels() == ['…', '3', '4', '5', '6', '7', '…']
pager.set(8, 9)
assert labels() == ['…', '5', '6', '7', '8', '9']
assert pager.next.size().width() == pager.next.size().height() == 30
sip.delete(pager)

bar = StatusFilter()
bar.set_counts([128, 24, 104])
assert [bar.text(i) for i in range(3)] == [
    'Tất cả  128', 'Chưa hoàn thành  24', 'Đã hoàn thành  104']
assert bar.items[1].text == 'Chưa hoàn thành (24)'  # Compact dropdown.
changes = []
bar.currentIndexChanged.connect(changes.append)
bar.show()
bar.setCurrentIndex(2)
assert changes == [2] and bar.status().value == 'Đã hoàn thành'
assert bar.height() == 36
sip.delete(bar)
"""
    )


def test_confirm_box_cancels_by_default():
    run_python(
        SETUP
        + """
from PyQt6.QtCore import QTimer
from xaydungso.presentation.confirm import ConfirmBox

window = QWidget()
window.resize(800, 600)
window.show()


def answer(act):
    box = ConfirmBox('Xóa hồ sơ?', 'Không thể hoàn tác.', window, yes='Xóa hồ sơ')
    assert box.yesButton.property('variant') == 'danger'
    assert box.cancelButton.property('variant') == 'secondary'
    layout = box.buttonLayout
    assert layout.indexOf(box.cancelButton) < layout.indexOf(box.yesButton)
    QTimer.singleShot(100, lambda: act(box))
    result = box.exec()
    sip.delete(box)
    return bool(result)


assert answer(lambda box: QTest.keyClick(box.cancelButton, Qt.Key.Key_Space)) is False
assert answer(lambda box: QTest.keyClick(box, Qt.Key.Key_Escape)) is False
assert answer(lambda box: box.reject()) is False
assert answer(lambda box: QTest.mouseClick(box.yesButton, left)) is True
box = ConfirmBox('Xóa hồ sơ?', 'Không thể hoàn tác.', window)
box.show()
QTest.qWait(50)
assert box.focusWidget() is box.cancelButton
box.hide()
sip.delete(box)
sip.delete(window)
"""
    )


def test_calculator_highlights_four_results_and_keeps_the_copied_labels():
    run_python(
        SETUP
        + """
from PyQt6.QtWidgets import QLabel
from xaydungso.domain.calculator_form import ROWS
from xaydungso.presentation.calculator_page import CalculatorPage

page = CalculatorPage()
assert list(page.values) == [name for name, _, _ in ROWS]  # All eight, in order.
large = [n for n, v in page.values.items() if v.property('role') == 'metricValue']
assert large == ['total_floor_area', 'floor_area_ratio', 'building_density',
                 'total_height']  # Cards; the other four are key-value lines.
assert 'Thông số chung' in [l.text() for l in page.findChildren(QLabel)]
texts = [label.text() for label in page.findChildren(QLabel)]
assert 'SỐ TẦNG TRONG NHÓM' in texts
assert 'Tổng số tầng' in texts and 'Chiều cao công trình' in texts
hint = next(w for w in page.findChildren(QLabel) if w.text() == 'SỐ TẦNG TRONG NHÓM')
assert 'cùng diện tích' in hint.toolTip()
assert [label for _, label, _ in ROWS][4] == 'Số tầng'  # Copied text unchanged.
sip.delete(page)
"""
    )
