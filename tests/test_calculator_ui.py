"""Tính toán, driven through its widgets."""

from test_foundation import run_python

SETUP = """
from PyQt6 import sip
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication
import xaydungso.presentation.calculator_page as module
from xaydungso.presentation.calculator_page import CalculatorPage

app = QApplication([])
page = CalculatorPage()
page.resize(1060, 740)
page.show()
left = Qt.MouseButton.LeftButton


def click(button):
    QTest.mouseClick(button, left)
    app.processEvents()


def enter(edit, text):
    edit.clear()
    QTest.keyClicks(edit, text)


def shown():
    return [value.text() for value in page.values.values()]


def fill_acceptance():
    enter(page.land, '124')
    enter(page.rows[0].area, '98.57')
    enter(page.rows[0].height_, '3.7')
    click(page.add_button)
    enter(page.rows[1].area, '45')
    enter(page.rows[1].height_, '3.5')
    enter(page.roof, '0.8')
    enter(page.base, '0.45')


EXPECTED = ['85.20%', '105.648 m²', '98.57 m²', '143.57 m²', '2', '1.1578',
            '79.49%', '8.45 m']
"""
END = """
sip.delete(page)
"""


def test_acceptance_case_recalculates_and_copies():
    run_python(
        SETUP
        + """
assert shown() == ['—'] * 4 + ['1'] + ['—'] * 3
assert not page.copy_button.isEnabled() and not page.reset_button.isEnabled()
assert 'Diện tích lô đất' in page.missing.text() and not page.problems.isVisible()
enter(page.land, '124')  # Results appear one by one, with no button to press.
assert shown()[:3] == ['85.20%', '105.648 m²', '—']
fill_acceptance()
assert shown() == EXPECTED
assert not page.missing.isVisible() and not page.problems.isVisible()
assert not page.warnings.isVisible()
click(page.copy_button)
text = app.clipboard().text()
assert text.splitlines()[0] == 'Mật độ xây dựng tối đa: 85.20%'
assert len(text.splitlines()) == 8
assert page.feedback.text() == 'Đã sao chép kết quả.'
enter(page.base, '0.5')
assert shown()[-1] == '8.5 m' and page.feedback.text() == ''
"""
        + END
    )


def test_floor_groups_are_added_edited_and_removed():
    run_python(
        SETUP
        + """
fill_acceptance()
first, second = page.rows
click(page.add_button)
third = page.rows[2]
enter(third.area, '10')
enter(third.height_, '2')
enter(second.quantity, '3')
assert [r.name.text() for r in page.rows] == ['Tầng 1', 'Tầng 2–4', 'Tầng 5']
assert shown()[3:5] == ['243.57 m²', '5'] and shown()[-1] == '17.45 m'
click(second.delete)  # A middle group: the others keep their own values.
assert page.rows == [first, third] and third.name.text() == 'Tầng 2'
assert shown()[3:5] == ['108.57 m²', '2']
click(first.delete)
assert page.rows == [third] and shown()[2] == '10 m²'
assert not third.delete.isEnabled()
page.remove_floor(third)
assert page.rows == [third]
for _ in range(12):
    click(page.add_button)
last = page.rows[-1]
QTest.qWait(50)
assert page.missing.text().endswith('; … và 19 ô khác')
area = page.scroll.viewport().rect()
assert area.contains(last.mapTo(page.scroll.viewport(), last.rect().center()))
"""
        + END
    )


def test_wrong_values_are_explained_and_limits_warned():
    run_python(
        SETUP
        + """
fill_acceptance()
enter(page.rows[1].area, '45.125')
assert page.rows[1].area.property('wrong') and page.rows[1].area.toolTip()
assert page.problems.isVisible() and 'Tầng 2, diện tích' in page.problems.text()
assert shown()[3] == '—' and shown()[2] == '98.57 m²'
assert not page.copy_button.isEnabled()
enter(page.rows[1].area, '45,1250')
assert not page.rows[1].area.property('wrong')
assert not page.rows[1].area.toolTip() and not page.problems.isVisible()
assert shown()[3] == '143.695 m²'
enter(page.rows[1].quantity, '0')
assert 'số nguyên' in page.problems.text() and shown()[4] == '—'
enter(page.rows[1].quantity, '20')
assert page.values['floor_area_ratio'].property('over')
enter(page.rows[0].area, '110')
assert page.values['building_area'].property('over')
assert 'vượt diện tích' in page.warnings.text() and '7 lần' in page.warnings.text()
assert page.copy_button.isEnabled()
click(page.copy_button)
assert app.clipboard().text().count('Lưu ý:') == 2
"""
        + END
    )


def test_reset_asks_first():
    run_python(
        SETUP
        + """
fill_acceptance()
answer = 0
class Box:
    def __init__(self, *_, **__): pass
    def exec(self): return answer
module.ConfirmBox = Box
click(page.reset_button)
assert shown() == EXPECTED
answer = 1
click(page.reset_button)
assert len(page.rows) == 1 and page.form() == module.FormText()
assert shown() == ['—'] * 4 + ['1'] + ['—'] * 3
assert not page.reset_button.isEnabled()
fill_acceptance()
assert shown() == EXPECTED
"""
        + END
    )


def test_vertical_workspace_grows_with_floors_and_wraps_cards():
    run_python(
        SETUP
        + """
QTest.qWait(50)
cards = page.metric_cards
assert page.metric_columns == 4 and len({c.y() for c in cards}) == 1
assert page.floor_total.text() == 'Tổng: 1 tầng'
before = page.floor_list.height()
gap = page.add_button.y() - page.floor_list.geometry().bottom()
fill_acceptance()
enter(page.rows[1].quantity, '2')
QTest.qWait(50)
assert page.floor_total.text() == 'Tổng: 3 tầng'
assert page.floor_list.height() == 2 * before  # No inner scroll: rows add height.
assert page.add_button.y() - page.floor_list.geometry().bottom() == gap
assert page.land.y() == page.roof.y() == page.base.y()  # One row of inputs.
module.METRIC_WRAP_WIDTH = 1000  # Offscreen fonts are wide: test the switch only.
page.resize(900, 740)
QTest.qWait(50)
assert page.metric_columns == 2 and len({c.y() for c in cards}) == 2
page.resize(1060, 740)
QTest.qWait(50)
assert page.metric_columns == 4
"""
        + END
    )
