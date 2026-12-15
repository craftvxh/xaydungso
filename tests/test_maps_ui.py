"""Trích xuất tọa độ > Quản lý bản đồ, driven through its widgets."""

from test_foundation import run_python

SETUP = """
import threading
import time
from pathlib import Path
from PyQt6 import sip
from PyQt6.QtCore import QTimer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QLabel
import xaydungso.presentation.map_dialog as dialogs
import xaydungso.presentation.maps_tab as module
from xaydungso.application.maps import MapService, long_path
from xaydungso.application.ports import CadDocument, CadError
from xaydungso.core.paths import data_directory
from xaydungso.infrastructure.database import Database
from xaydungso.infrastructure.maps import SqliteMaps
from xaydungso.presentation.coordinates_page import CoordinatesPage

app = QApplication([])
folder = Path(long_path(str(data_directory())))
db = Database(folder / 'maps.sqlite3')
db.initialize()


class Cad:
    calls, error, gate, threads = [], None, None, []
    def __enter__(self): return self
    def __exit__(self, *_): pass
    def connect(self):
        self.threads.append(threading.get_ident())
        if self.gate: assert self.gate.wait(10)
        if self.error: raise self.error
    def open_document(self, path):
        self.calls.append(str(path))
        return CadDocument(False, False)


service = MapService(SqliteMaps(db), Cad)


def dwg(name):
    path = folder / name
    path.write_bytes(b'dwg')
    return str(path)


def idle(runner):
    limit = time.monotonic() + 10
    QTest.qWait(10)
    while runner.busy:
        assert time.monotonic() < limit
        QTest.qWait(10)


def cell_texts(tab, row, column):
    holder = tab.table.cellWidget(row, column)
    return [w.text() for w in holder.findChildren(QLabel) if w.text()]


def in_dialog(tab, action):
    # exec() blocks: run the action once the dialog is up.
    failures = []
    def step():
        try:
            action(tab.editor)
        except BaseException as error:
            failures.append(error)
            tab.editor.saving = False
            tab.editor.reject()
    QTimer.singleShot(50, step)
    return failures
"""


def test_maps_tab_crud_sync_and_open():
    run_python(
        SETUP
        + """
page = CoordinatesPage(service, None)
tab, runner = page.maps_tab, page.runner
page.resize(1100, 700)
page.stack.setCurrentWidget(tab)
page.show()
seen = []
box = page.extraction_tab.map_box
tab.maps_changed.connect(lambda items: seen.append([i.map.name for i in items]))
page.refresh(); idle(runner)
assert tab.empty.isVisible() and not tab.table.isVisible()

# Add: browse suggests the file name; a typed name is kept.
first = dwg('Tờ 12.dwg')
dialogs.QFileDialog.getOpenFileName = lambda *a: (first.replace('\\\\', '/'), '')
def add(dialog):
    dialog.save_button.click()
    assert dialog.error.text() and not dialog.saving
    dialog.browse_button.click()
    assert dialog.path.text() == first and dialog.name.text() == 'Tờ 12'
    dialog.name.setText('Bản đồ A')
    dialog.path.setText(first + ' ')
    assert dialog.name.text() == 'Bản đồ A'
    dialog.save_button.click()
errors = in_dialog(tab, add)
tab.add_button.click(); idle(runner)
assert not errors, errors
assert seen[-1] == ['Bản đồ A'] and 'Đã lưu' in page.feedback.text()
assert tab.table.item(0, 1).text() == first
assert 'Sẵn sàng' in cell_texts(tab, 0, 2)[0]

# Duplicate: the dialog stays open with the error and the typed values.
second = dwg('b.dwg')
def duplicate(dialog):
    dialog.path.setText(first.upper())
    dialog.name.setText('B')
    dialog.save_button.click()
    idle(runner)
    assert 'đã có' in dialog.error.text() and dialog.name.text() == 'B'
    dialog.path.setText(second)
    dialog.save_button.click()
errors = in_dialog(tab, duplicate)
tab.add_button.click(); idle(runner)
assert not errors, errors
assert seen[-1] == ['Bản đồ A', 'B']

# Default: sorted first, at most one, selection follows the id.
b = next(i for i in tab.items if i.map.name == 'B')
tab.table.selectRow(1)
tab.set_default(b); idle(runner)
assert seen[-1] == ['B', 'Bản đồ A'] and tab.selected_id() == b.map.id
assert cell_texts(tab, 0, 3) == ['Mặc định']
assert [box.itemText(i) for i in range(box.count())] == ['B — mặc định', 'Bản đồ A']
page.refresh(); idle(runner)
assert page.extraction_tab.map_id == b.map.id and box.currentIndex() == 0
assert service.get_default().id == b.map.id

# Edit keeps the id.
def rename(dialog):
    assert dialog.path.text() == second
    dialog.name.setText('B mới')
    dialog.save_button.click()
errors = in_dialog(tab, rename)
tab.edit(tab.items[0].map); idle(runner)
assert not errors, errors
assert box.currentText() == 'B mới — mặc định'
assert tab.items[0].map.name == 'B mới' and tab.items[0].map.id == b.map.id

# Search, Vietnamese letters ignoring case.
tab.search.setText('BẢN ĐỒ'); QTest.qWait(350)
assert [i.map.name for i in tab.shown] == ['Bản đồ A']
tab.search.clear(); QTest.qWait(350)

# Open: off the UI thread, actions disabled, UI alive.
Cad.gate = threading.Event()
tab.open(tab.items[0])
QTest.qWait(50)
assert 'Đang mở' in page.feedback.text()
assert not any(b.isEnabled() for b in tab.actions + [tab.add_button])
Cad.gate.set(); idle(runner)
assert Cad.calls == [second] and 'trong AutoCAD' in page.feedback.text()
assert Cad.threads[0] != threading.get_ident()
assert all(b.isEnabled() for b in tab.actions + [tab.add_button])

# Errors are shown in Vietnamese and leave the list usable.
Cad.gate, Cad.error = None, CadError('Máy này chưa cài AutoCAD')
tab.open(tab.items[0]); idle(runner)
assert 'chưa cài AutoCAD' in page.feedback.text()
Cad.error = RuntimeError('secret')
tab.open(tab.items[0]); idle(runner)
assert 'secret' not in page.feedback.text() and page.feedback.text()

# A moved file stays listed, with its status.
Path(first).unlink()
tab.refresh_button.click(); idle(runner)
assert 'Không tìm thấy file' in cell_texts(tab, 1, 2)[0]

# Delete: asks first, clears selection and default, keeps the file.
module.ConfirmBox.exec = lambda self: 0
tab.delete(tab.items[0]); idle(runner)
assert len(tab.items) == 2
module.ConfirmBox.exec = lambda self: 1
tab.delete(tab.items[0]); idle(runner)
assert seen[-1] == ['Bản đồ A'] and tab.selected_id() is None
assert page.extraction_tab.map_id is None and box.currentIndex() == -1
assert box.count() == 1 and 'không mở được' in box.itemText(0)
assert service.get_default() is None and Path(second).read_bytes() == b'dwg'

# A new page (restart) shows the same list.
again = CoordinatesPage(service, None)
again.refresh(); idle(again.runner)
assert [i.map.name for i in again.maps_tab.items] == ['Bản đồ A']
sip.delete(page); sip.delete(again)  # Before QApplication goes, as app.py does.
"""
    )


def test_main_window_integration():
    run_python(
        SETUP
        + """
from xaydungso.application.dashboard import Dashboard
from xaydungso.application.records import Records
from xaydungso.application.reminders import Reminders
from xaydungso.core.config import AppSettings
from xaydungso.infrastructure.dashboard import SqliteDashboard
from xaydungso.infrastructure.records import SqliteRecords
from xaydungso.infrastructure.reminders import SqliteReminders
from xaydungso.presentation.main_window import MainWindow

class Background:
    def running(self): return False
    def status(self): return False

service.create('A', dwg('a.dwg'))
records = Records(SqliteRecords(db), None)
window = MainWindow(AppSettings(), records, Reminders(SqliteReminders(db)),
    Background(), folder / 'x.xlsx', Dashboard(SqliteDashboard(db)),
    tray=False, maps=service)
window.show()
page = window.coordinates_page
idle(window.runner)
assert page.maps_tab.items == []  # Not loaded until shown.
window.switchTo(page); idle(page.runner)
assert len(page.maps_tab.items) == 1

# AutoCAD work neither blocks the shared queue nor lets the window close.
Cad.gate = threading.Event()
page.maps_tab.open(page.maps_tab.items[0])
done = []
window.runner.submit(lambda: 1, done.append, done.append)
QTest.qWait(100)
assert done == [1]
window.switchTo(window.dashboard_page); idle(window.runner)
assert not window.close()
assert window.stackedWidget.currentWidget() is page
assert 'AutoCAD' in page.feedback.text()
Cad.gate.set(); idle(page.runner); idle(window.runner)
assert window.close()
sip.delete(window)
"""
    )
