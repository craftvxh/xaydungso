"""CoordinateExtractionService and the extraction tab, with fake OCR and AutoCAD."""

import pytest
from test_foundation import run_python

from xaydungso.application.coordinate_extraction import CoordinateExtractionService
from xaydungso.application.maps import MapService
from xaydungso.application.ports import CadDocument, CadError
from xaydungso.domain.coordinate_table import Cell, Row, Table
from xaydungso.domain.records import ValidationError
from xaydungso.infrastructure.maps import SqliteMaps

ROWS = [
    ("2314219.82", "407194.90"),
    ("2314202.93", "407196.10"),
    ("2314202.41", "407191.63"),
    ("2314219.48", "407190.28"),
]


class Cad:
    def __init__(self, warnings=(), error=None):
        self.calls, self.warnings, self.error = [], list(warnings), error

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.calls.append("exit")

    def connect(self):
        self.calls.append("connect")
        if self.error:
            raise self.error

    def open_document(self, path):
        self.calls.append(("open", path))
        return CadDocument(False, False)

    def check_location(self, coordinates):
        self.calls.append("check")
        return self.warnings

    def draw_polygon(self, coordinates):
        self.calls.append(("draw", [f"{x},{y}" for x, y in coordinates]))
        return "1"

    def zoom_to_coordinates(self, coordinates):
        self.calls.append("zoom")


class Images:
    def __init__(self, table):
        self.table, self.seen = table, []

    def extract(self, image):
        self.seen.append(image)
        return self.table


@pytest.fixture
def setup(database, tmp_path):
    def make(cad, table=Table()):
        path = tmp_path / "Bản đồ.dwg"
        path.write_bytes(b"dwg")
        maps = MapService(SqliteMaps(database), lambda: cad)
        item = maps.create("A", str(path))
        return CoordinateExtractionService(Images(table), maps, lambda: cad), item, path

    return make


def test_opens_checks_draws_and_zooms_in_order(setup):
    cad = Cad()
    service, item, path = setup(cad)
    result = service.open_in_autocad(item.id, ROWS)
    assert result.drawn and result.warnings == () and result.writable
    # AutoCAD order: Y first. Location is checked before drawing changes extents.
    drawn = [f"{y},{x}" for x, y in ROWS]
    expected = [
        "connect",
        ("open", item.path),
        "check",
        ("draw", drawn),
        "zoom",
        "exit",
    ]
    assert cad.calls == expected
    assert path.read_bytes() == b"dwg"


def test_location_warning_stops_before_drawing(setup):
    cad = Cad(["Thửa đất nằm ngoài phạm vi bản vẽ."])
    service, item, _ = setup(cad)
    result = service.open_in_autocad(item.id, ROWS)
    assert not result.drawn and result.warnings
    assert not any(c[0] == "draw" for c in cad.calls)
    assert service.open_in_autocad(item.id, ROWS, accept_location=True).drawn
    assert sum(c[0] == "draw" for c in cad.calls) == 1


@pytest.mark.parametrize(
    "rows",
    [
        [],
        ROWS[:2],
        [*ROWS, ("", "407190.28")],
        [*ROWS[:3], ("2314219.48", "4O7190.28")],
    ],
)
def test_invalid_rows_never_reach_autocad(setup, rows):
    cad = Cad()
    service, item, _ = setup(cad)
    with pytest.raises(ValidationError):
        service.open_in_autocad(item.id, rows)
    assert cad.calls == []


def test_missing_file_and_missing_map(setup):
    cad = Cad()
    service, item, path = setup(cad)
    with pytest.raises(ValidationError, match="không còn tồn tại"):
        service.open_in_autocad(item.id + 1, ROWS)
    path.unlink()
    with pytest.raises(ValidationError, match="Không tìm thấy"):
        service.open_in_autocad(item.id, ROWS)
    assert cad.calls == []


def test_autocad_failure_is_passed_on_and_released(setup):
    cad = Cad(error=CadError("chưa cài"))
    service, item, _ = setup(cad)
    with pytest.raises(CadError):
        service.open_in_autocad(item.id, ROWS)
    assert cad.calls == ["connect", "exit"]


def test_extract_whole_or_area(setup):
    import numpy as np

    row = Row(1, Cell("2314219.82"), Cell("407194.90"))
    service, _, _ = setup(Cad(), Table((row,)))
    image = np.arange(100 * 80).reshape(80, 100)
    assert service.extract(image).rows == (row,)
    service.extract(image, (10, 20, 60, 50))
    whole, part = service.images.seen
    assert whole is image and np.array_equal(part, image[20:50, 10:60])


def test_no_table_is_an_understandable_error(setup):
    service, _, _ = setup(Cad(), Table((), ("Chữ quá nhỏ.",)))
    with pytest.raises(ValidationError, match="Không tìm thấy bảng.*Chữ quá nhỏ"):
        service.extract(object())


SETUP = """
import sys
sys.path.insert(0, 'tests')
import threading
import time
from pathlib import Path
import numpy as np
from PyQt6 import sip
from PyQt6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from PyQt6.QtGui import QDropEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication
import xaydungso.presentation.extraction_tab as module
from test_coordinate_extraction import Cad, ROWS
from xaydungso.application.coordinate_extraction import CoordinateExtractionService
from xaydungso.application.maps import MapService
from xaydungso.core.paths import data_directory
from xaydungso.domain.coordinate_table import CONFLICT, Cell, Row, Table
from xaydungso.domain.records import ValidationError
from xaydungso.infrastructure.database import Database
from xaydungso.infrastructure.image_tools import LazyImageTools
from xaydungso.infrastructure.maps import SqliteMaps
from xaydungso.presentation.coordinates_page import CoordinatesPage
from xaydungso.presentation.extraction_tab import State

app = QApplication([])
folder = data_directory()
db = Database(folder / 'maps.sqlite3')
db.initialize()
cad = Cad()
maps = MapService(SqliteMaps(db), lambda: cad)


def dwg(name):
    path = folder / name
    path.write_bytes(b'dwg')
    return str(path)


def cells(doubt=None):
    rows = []
    for i, (x, y) in enumerate(ROWS):
        box = (10.0, 20.0 + 30 * i, 60.0, 40.0 + 30 * i)
        right = (80.0, 20.0 + 30 * i, 140.0, 40.0 + 30 * i)
        bad = (CONFLICT,) if i == doubt else ()
        seen = (x, x.replace('8', '3')) if i == doubt else (x,)
        rows.append(Row(i + 1, Cell(x, 0.9, box, box, seen, bad),
                        Cell(y, 0.99, right, right, (y,))))
    return rows


class Tools(LazyImageTools):
    table, gate, seen, threads, error = Table(tuple(cells())), None, [], [], None
    def extract(self, image):
        self.threads.append(threading.get_ident())
        if self.gate: assert self.gate.wait(10)
        if self.error: raise self.error
        self.seen.append(image.shape)
        return self.table


tools = Tools()
service = CoordinateExtractionService(tools, maps, lambda: cad)
page = CoordinatesPage(maps, service)
tab = page.extraction_tab
page.resize(1100, 720)
page.show()
answers = []
module.ConfirmBox.exec = lambda self: answers.pop(0)


def idle():
    limit = time.monotonic() + 15
    QTest.qWait(10)
    while page.runner.busy:
        assert time.monotonic() < limit
        QTest.qWait(10)


def picture(name='a.png', size=(200, 300)):
    import cv2
    path = folder / name
    path.write_bytes(cv2.imencode('.png', np.full((*size, 3), 255, np.uint8))[1].tobytes())
    return str(path)


def edit(row, column, text):
    tab.table.item(row, column).setText(text)


def done():
    sip.delete(page)
"""


def test_full_workflow_and_states():
    run_python(
        SETUP
        + """
assert tab.state is State.IDLE and not tab.extract_button.isEnabled()
assert not tab.open_button.isEnabled() and not tab.copy_button.isEnabled()
a = maps.create('A', dwg('a.dwg')); b = maps.create('B', dwg('b.dwg'))
maps.set_default(b.id)
page.refresh(); idle()
assert tab.map_id == b.id and tab.map_path.text() == b.path  # Default chosen.

# A file, then recognition off the UI thread with a progress bar.
tab.load_file(picture()); idle()
assert tab.state is State.LOADED and tab.extract_button.isEnabled()
tools.gate = threading.Event()
tab.extract_button.click(); QTest.qWait(50)
assert tab.state is State.PROCESSING and tab.progress.isVisible()
assert not tab.choose_button.isEnabled() and not tab.extract_button.isEnabled()
tools.gate.set(); idle(); tools.gate = None
assert tools.threads[0] != threading.get_ident()
assert not tab.progress.isVisible()

# Shown as STT, X, Y.
shown = [[tab.table.item(r, c).text() for c in range(3)] for r in range(4)]
assert shown == [[str(i + 1), x, y] for i, (x, y) in enumerate(ROWS)]
assert tab.state is State.REVIEW
assert tab.copy_button.isEnabled() and not tab.open_button.isEnabled()

# Copy keeps digits and order, and says it is unconfirmed.
tab.copy_button.click()
expected = [f'{y},{x}' for x, y in ROWS]
assert app.clipboard().text() == ' '.join(['PL', *expected, expected[0]])
assert 'chưa được xác nhận' in page.feedback.text()

# Selecting a cell shows where it was read.
tab.table.setCurrentCell(1, 2)
assert tab.view.mark.left() == 80 and tab.view.mark.top() == 50
tab.table.setCurrentCell(1, 0)
assert tab.view.mark.left() == 10 and tab.view.mark.right() == 140

tab.confirm.setChecked(True)
assert tab.state is State.READY and tab.open_button.isEnabled()
tab.open_button.click()
assert tab.state is State.OPENING and not tab.open_button.isEnabled()
idle()
assert cad.calls[1] == ('open', b.path) and ('draw', expected) in cad.calls
assert 'chưa được lưu' in page.feedback.text() and tab.state is State.READY

# Any edit needs a new confirmation, and AutoCAD gets the edited value.
edit(0, 2, '407194.95')
assert not tab.confirm.isChecked() and not tab.open_button.isEnabled()
assert tab.state is State.REVIEW
tab.confirm.setChecked(True)
cad.calls.clear()
tab.map_box.setCurrentIndex(1)  # The other map.
assert tab.map_id == a.id
tab.open_button.click(); idle()
assert cad.calls[1] == ('open', a.path)
assert cad.calls[3][1][0] == '407194.95,2314219.82'

# Selecting the same text again is not an edit.
edit(0, 2, '407194.95')
assert tab.confirm.isChecked()
done()
"""
    )


def test_editing_validation_and_marks():
    run_python(
        SETUP
        + """
maps.create('A', dwg('a.dwg')); page.refresh(); idle()
tab.map_box.setCurrentIndex(0)
tools.table = Table(tuple(cells(doubt=2)), ('Ảnh mờ.',))
tab.load_file(picture()); idle(); tab.extract(); idle()
item = tab.table.item(2, 1)
assert 'khác nhau' in item.toolTip() and ROWS[2][0].replace('8', '3') in item.toolTip()
assert item.background().color().name() == '#fef3c7'
assert item.text() == ROWS[2][0]  # Never replaced.
assert 'Ảnh mờ.' in tab.issues.text() and '1 ô nghi vấn' in tab.issues.text()

# An invalid value blocks; correcting it unblocks and clears the mark.
edit(2, 1, '23142O2.41')
assert item.background().color().name() == '#fee2e2'
assert not tab.confirm.isEnabled() and not tab.copy_button.isEnabled()
assert tab.table.rows()[2][0] == '23142O2.41'  # Not repaired.
edit(2, 1, '2314202,41')
assert tab.table.doubts() == 0 and tab.confirm.isEnabled()
assert 'lẫn' in tab.issues.text()
edit(2, 1, '2314202.41')
assert 'lẫn' not in tab.issues.text()

# Add after the current row, remove, order kept.
tab.confirm.setChecked(True)
tab.table.setCurrentCell(1, 1)
tab.add_button.click()
assert len(tab.table.points) == 5 and tab.table.rows()[2] == ('', '')
assert not tab.confirm.isChecked() and not tab.copy_button.isEnabled()
edit(2, 2, '407193.00'); edit(2, 1, '2314202.60')
assert tab.table.checked.valid
tab.table.setCurrentCell(2, 1)
tab.remove_button.click()
assert tab.table.rows() == ROWS
tab.table.setCurrentCell(3, 1); tab.remove_button.click()
tab.table.setCurrentCell(2, 1); tab.remove_button.click()
assert not tab.copy_button.isEnabled() and '3 điểm' in tab.issues.text()

# Discarding asks first: new image, new extraction, rotate, clear.
answers[:] = [0, 0, 0, 0]
tab.load_file(picture('b.png')); tab.extract(); tab.rotate(); tab.clear()
idle()
assert answers == [] and len(tab.table.points) == 2
answers[:] = [1]
tab.clear_button.click()
assert tab.table.points == [] and tab.state is State.LOADED
tab.add_button.click()  # Typing points by hand works too.
assert len(tab.table.points) == 1
done()
"""
    )


def test_location_question_and_errors():
    run_python(
        SETUP
        + """
a = maps.create('A', dwg('a.dwg')); page.refresh(); idle()
tab.load_file(picture()); idle(); tab.extract(); idle()
tab.confirm.setChecked(True)
assert not tab.open_button.isEnabled()  # No map chosen, no default.
tab.map_box.setCurrentIndex(0)
assert tab.open_button.isEnabled()

cad.warnings = ['Thửa đất nằm ngoài phạm vi bản vẽ.']
drawn = lambda: sum(c[0] == 'draw' for c in cad.calls)
answers[:] = [0]; tab.open_button.click(); idle()
assert drawn() == 0 and 'chưa vẽ' in page.feedback.text()
answers[:] = [1]; tab.open_button.click(); idle(); idle()
assert drawn() == 1 and answers == []

# The file disappears after it was listed.
Path(a.path).unlink()
tab.open_button.click(); idle()
assert 'Không tìm thấy file' in page.feedback.text() and tab.state is State.ERROR
assert drawn() == 1
page.refresh(); idle()
assert not tab.open_button.isEnabled() and 'Không tìm thấy' in tab.map_path.text()

# Extraction errors keep the image and allow another try.
answers[:] = [1]
tools.error = ValidationError('Không tìm thấy bảng tọa độ.')
tab.extract(); idle()
assert tab.state is State.ERROR and 'Không tìm thấy bảng' in page.feedback.text()
assert tab.extract_button.isEnabled()
tools.error = RuntimeError('secret 407194.90')
tab.extract(); idle()
assert 'secret' not in page.feedback.text() and page.feedback.text()
tools.error = None
for _ in range(3):  # Repeated extractions.
    answers[:] = [1]
    tab.extract(); idle()
    assert tab.table.rows() == ROWS and tab.state is State.REVIEW
    assert not tab.confirm.isChecked()
(folder / 'bad.png').write_bytes(b'nope')
answers[:] = [1]
tab.load_file(str(folder / 'bad.png')); idle()
assert 'hỏng' in page.feedback.text() and tab.table.rows() == ROWS
done()
"""
    )


def test_image_input_zoom_area_and_rotation():
    run_python(
        SETUP
        + """
# Paste pixels.
from PyQt6.QtGui import QColor, QImage
image = QImage(300, 200, QImage.Format.Format_RGB32); image.fill(QColor('white'))
app.clipboard().setImage(image)
tab.setFocus()
tab.paste(); idle()
assert tab.image.shape == (200, 300, 3)
# Nothing usable on the clipboard: message, image kept.
app.clipboard().setText('abc'); tab.paste(); idle()
assert 'Clipboard' in page.feedback.text() and tab.image is not None
# A copied file.
mime = QMimeData(); mime.setUrls([QUrl.fromLocalFile(picture('c.png', (400, 500)))])
app.clipboard().setMimeData(mime); tab.paste(); idle()
assert tab.image.shape == (400, 500, 3)

# Drag and drop.
drop = QMimeData(); drop.setUrls([QUrl.fromLocalFile(picture('ảnh thả.png'))])
event = QDropEvent(QPointF(5, 5), Qt.DropAction.CopyAction, drop,
                   Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
tab.view.dropEvent(event); idle()
assert tab.image.shape == (200, 300, 3)

# Zoom.
fit = tab.view.transform().m11()
tab.zoom_in.click()
assert tab.view.transform().m11() > fit and not tab.view.fitted
tab.zoom_fit.click()
assert abs(tab.view.transform().m11() - fit) < 1e-6

# Select an area with the mouse; only it is recognized, marks are shifted back.
view = tab.view
def at(x, y): return view.mapFromScene(QPointF(x, y))
QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=at(50, 40))
QTest.mouseMove(view.viewport(), at(250, 160))
QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=at(250, 160))
x0, y0, x1, y1 = view.selected_area()
assert abs(x0 - 50) < 4 and abs(y0 - 40) < 4 and abs(x1 - 250) < 4 and abs(y1 - 160) < 4
assert tab.area_button.isVisible()
tab.extract(); idle()
assert tools.seen[-1][:2] == (y1 - y0, x1 - x0)
tab.table.setCurrentCell(0, 1)
assert tab.view.mark.left() == 10 + x0 and tab.view.mark.top() == 20 + y0
# Dragging beyond the picture stays inside it.
QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=at(100, 100))
QTest.mouseMove(view.viewport(), QPoint(9999, 9999))
QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(9999, 9999))
assert view.selected_area()[2:] == (300, 200)
tab.area_button.click()
assert view.selected_area() is None
answers[:] = [1]
tab.extract(); idle()
assert tools.seen[-1][:2] == (200, 300)

# Rotation.
answers[:] = [1]
tab.rotate_button.click()
assert tab.image.shape == (300, 200, 3) and tab.table.points == []
assert tab.state is State.LOADED

# Xóa ảnh: back to no image; with coordinates shown it asks first.
tab.extract(); idle()
assert tab.table.points and tab.remove_image_button.isEnabled()
answers[:] = [0]
tab.remove_image_button.click()
assert tab.image is not None and tab.table.points  # Kept.
answers[:] = [1]
tab.remove_image_button.click()
assert tab.image is None and tab.table.points == [] and view.pixmap is None
assert tab.state is State.IDLE and not tab.remove_image_button.isEnabled()
assert not tab.extract_button.isEnabled() and tab.paste_button.isEnabled()
done()
"""
    )


def test_real_pipeline_through_the_tab():
    """Image file -> OpenCV -> PP-OCR -> table -> fake AutoCAD."""
    run_python(
        SETUP
        + """
import cv2
from test_image_preprocessing import ROWS as PRINTED, table
real = CoordinateExtractionService(LazyImageTools(), maps, lambda: cad)
tab.service = real
maps.set_default(maps.create('A', dwg('a.dwg')).id); page.refresh(); idle()
path = folder / 'Bảng tọa độ.png'
path.write_bytes(cv2.imencode('.png', table()[0])[1].tobytes())
before = path.read_bytes()
tab.load_file(str(path)); idle()
tab.extract()
limit = time.monotonic() + 100
while page.runner.busy:
    assert time.monotonic() < limit
    QTest.qWait(20)
assert tab.table.rows() == [(x, y) for _, x, y in PRINTED], page.feedback.text()
tab.confirm.setChecked(True)
tab.open_button.click(); idle()
assert ('draw', [f'{y},{x}' for _, x, y in PRINTED]) in cad.calls
assert path.read_bytes() == before
done()
""",
        timeout=150,
    )
