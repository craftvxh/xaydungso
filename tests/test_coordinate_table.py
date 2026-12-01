"""Table reading from text positions, comparison of passes, and the OCR engine."""

import os
import socket
import subprocess
import sys

import numpy as np
import pytest
from test_image_preprocessing import ROWS, dim, table, tilt

from xaydungso.core.paths import ocr_models
from xaydungso.domain.coordinate_table import (
    CONFLICT,
    LOW,
    MISSING,
    NO_HEADER,
    ONE_PASS,
    POOR,
    SWAPPED,
    Table,
    TextItem,
    add_reading,
    distrust,
    merge_tables,
    read_table,
)
from xaydungso.domain.records import ValidationError
from xaydungso.infrastructure.ocr import OcrEngine, TableExtractor

H = 20


def item(text, x, y, confidence=0.99, width=None):
    width = width or len(text) * 10
    box = (x - width / 2, y - H / 2, x + width / 2, y + H / 2)
    return TextItem(text, confidence, box, box)


def page(rows=ROWS, x=200, y=400, header=("X (m)", "Y (m)"), top=100):
    items = []
    if header:
        items += [item("Số hiệu", 60, top), item(header[0], x, top)]
        items.append(item(header[1], y, top))
    for i, (label, vx, vy) in enumerate(rows, 1):
        level = top + i * 40
        items += [item(label, 60, level), item(vx, x, level), item(vy, y, level)]
    return items


def values(found):
    return [(r.x.text, r.y.text) for r in found.rows]


EXPECTED = [(x, y) for _, x, y in ROWS]


def test_reads_columns_by_header_in_any_item_order():
    items = page()
    for order in (items, items[::-1], sorted(items, key=lambda i: i.text)):
        found = read_table(order)
        assert values(found) == EXPECTED and found.header_found
        assert [r.label for r in found.rows] == ["1", "2", "3", "4"]
        assert [r.index for r in found.rows] == [1, 2, 3, 4]
        assert found.warnings == ()


def test_header_order_decides_not_position():
    assert values(read_table(page(x=400, y=200))) == EXPECTED
    # Even against the usual magnitudes: the heading is followed, with a warning.
    swapped = merge_tables([read_table(page(header=("Y (m)", "X (m)")))])
    assert values(swapped) == [(y, x) for x, y in EXPECTED]
    assert SWAPPED in swapped.warnings


@pytest.mark.parametrize(
    "names",
    [
        ("X", "Y"),
        ("X(m)", "Y(m)"),
        ("x (m)", "y (m)"),
        ("Tọa độ X", "Tọa độ Y"),
        ("× (m)", "γ(m)"),
    ],
)
def test_header_spellings(names):
    assert read_table(page(header=names)).header_found


def test_one_box_holding_both_headings():
    items = page(header=None)
    items.append(item("X (m)                Y (m)", 310, 100, width=260))
    found = read_table(items)
    assert found.header_found and values(found) == EXPECTED


def test_other_numeric_columns_and_text_are_ignored():
    items = page()
    for i in range(1, 5):
        items.append(item("16.93", 560, 100 + 40 * i))
        items.append(item("12345.67", 700, 100 + 40 * i))
    items.append(item("Thửa đất số 12345, tờ bản đồ 67890", 300, 30))
    items.append(item("0912345678", 300, 900))
    assert values(read_table(items)) == EXPECTED


def test_row_with_one_unread_cell_keeps_its_place():
    items = [i for i in page() if i.text != ROWS[1][2]]
    found = read_table(items)
    assert [x for x, _ in values(found)] == [x for x, _ in EXPECTED]
    assert found.rows[1].y.text == "" and found.rows[1].y.reasons == (MISSING,)
    assert found.rows[2].y.text == ROWS[2][2]


def test_whole_unread_column():
    items = [i for i in page() if i.text not in {r[2] for r in ROWS}]
    found = read_table(items)
    assert values(found) == [(x, "") for x, _ in EXPECTED]


def test_two_cells_read_as_one_line():
    items = [i for i in page() if i.text not in ROWS[0]]
    items.append(item(f"1   {ROWS[0][1]}    {ROWS[0][2]}", 260, 140, width=440))
    found = read_table(items)
    assert values(found) == EXPECTED


def test_thousands_space_is_not_a_cell_border():
    rows = [("1", "2 314 219.82", "407 194.90"), *ROWS[1:]]
    assert values(read_table(page(rows)))[0] == ("2 314 219.82", "407 194.90")


def test_side_by_side_blocks_read_left_then_right():
    left = page(ROWS[:2])
    right = [
        TextItem(i.text, i.confidence, *(((b[0] + 600, b[1], b[2] + 600, b[3]),) * 2))
        for i in page(ROWS[2:])
        for b in [i.box]
    ]
    assert values(read_table(right + left)) == EXPECTED


def test_stacked_blocks():
    assert values(read_table(page(ROWS[2:], top=400) + page(ROWS[:2]))) == EXPECTED


def test_slightly_uneven_levels():
    items = [
        TextItem(i.text, i.confidence, (b[0], b[1] + d, b[2], b[3] + d), i.source)
        for n, i in enumerate(page())
        for b, d in [(i.box, (n % 3) * 3)]
    ]
    assert values(read_table(items)) == EXPECTED


def test_without_header_columns_are_guessed_with_warning():
    for x, y in ((200, 400), (400, 200)):
        found = read_table(page(x=x, y=y, header=None))
        assert values(found) == EXPECTED
        assert not found.header_found and NO_HEADER in found.warnings


def test_nothing_to_read():
    assert read_table([]).rows == ()
    assert read_table([item("Giấy chứng nhận", 100, 100)]).rows == ()
    assert merge_tables([]).rows == () and merge_tables([Table(), Table()]).rows == ()


def test_text_is_never_corrected():
    rows = [("1", "23142I9.82", "4O7194.90"), *ROWS[1:]]
    assert values(read_table(page(rows)))[0] == ("23142I9.82", "4O7194.90")


# Passes


def test_agreeing_passes_are_not_marked():
    merged = merge_tables([read_table(page()), read_table(page())])
    assert values(merged) == EXPECTED
    assert not any(c.suspicious for r in merged.rows for c in (r.x, r.y))


def test_spaces_alone_are_not_a_conflict():
    rows = [("1", "2314219. 82", ROWS[0][2]), *ROWS[1:]]
    merged = merge_tables([read_table(page()), read_table(page(rows))])
    assert not merged.rows[0].x.suspicious


def test_conflict_is_marked_and_first_pass_kept():
    other = [("1", "2314219.32", ROWS[0][2]), *ROWS[1:]]
    merged = merge_tables([read_table(page()), read_table(page(other))])
    cell = merged.rows[0].x
    assert cell.text == "2314219.82" and cell.reasons == (CONFLICT,)
    assert cell.readings == ("2314219.82", "2314219.32")
    assert not merged.rows[0].y.suspicious and not merged.rows[1].x.suspicious


def test_lost_decimal_point_is_a_conflict():
    other = [("1", "231421982", ROWS[0][2]), *ROWS[1:]]
    merged = merge_tables([read_table(page()), read_table(page(other))])
    assert CONFLICT in merged.rows[0].x.reasons


@pytest.mark.parametrize("missing", range(4))
@pytest.mark.parametrize("swap", [False, True])
def test_row_seen_by_one_pass_stays_in_order_and_is_marked(missing, swap):
    full = read_table(page())
    lost = read_table(
        [i for i in page() if abs(i.box[1] + 10 - 140 - 40 * missing) > 5]
    )
    merged = merge_tables([lost, full] if swap else [full, lost])
    assert values(merged) == EXPECTED
    assert [ONE_PASS in r.x.reasons for r in merged.rows] == [
        i == missing for i in range(4)
    ]
    assert [r.index for r in merged.rows] == [1, 2, 3, 4]


def test_low_confidence_is_marked():
    items = [
        TextItem(i.text, 0.8 if i.text == ROWS[2][1] else 0.99, i.box, i.source)
        for i in page()
    ]
    merged = merge_tables([read_table(items)])
    assert merged.rows[2].x.reasons == (LOW,)


def test_high_confidence_does_not_clear_a_conflict():
    cell = merge_tables([read_table(page())]).rows[0].x
    again = add_reading(cell, "2314219.32", 1.0)
    assert again.reasons == (CONFLICT,) and again.text == cell.text
    assert add_reading(again, "2314219.82", 1.0).reasons == (CONFLICT,)
    assert add_reading(cell, "2314219. 82", 0.99) == cell
    assert CONFLICT in add_reading(cell, "", 0.0).reasons


def test_poor_image_marks_every_cell():
    found = merge_tables([read_table(page())])
    assert distrust(found, False) == found
    poor = distrust(found, True)
    assert all(c.reasons == (POOR,) for r in poor.rows for c in (r.x, r.y))
    assert values(poor) == EXPECTED and POOR in poor.warnings
    # One doubtful cell of eight casts doubt on the others.
    other = [("1", "2314219.32", ROWS[0][2]), *ROWS[1:]]
    mixed = merge_tables([read_table(page()), read_table(page(other))])
    marked = distrust(mixed, False)
    assert marked.rows[0].x.reasons == (CONFLICT,)
    assert marked.rows[3].y.reasons == (POOR,)


def test_gap_in_printed_numbers_is_reported():
    rows = [ROWS[0], *ROWS[2:]]
    found = merge_tables([read_table(page(rows))])
    assert any("không liên tục" in w for w in found.warnings)
    closed = [*ROWS, ROWS[0]]
    assert merge_tables([read_table(page(closed))]).warnings == ()


# Engine


def test_missing_models_are_reported(tmp_path):
    with pytest.raises(ValidationError, match="cài lại"):
        OcrEngine(tmp_path).read(np.zeros((40, 40, 3), np.uint8))


def test_models_are_local_files():
    names = {p.name for p in ocr_models().glob("*.onnx")}
    assert {"PP-OCRv6_det_small.onnx", "PP-OCRv6_rec_small.onnx"} <= names


@pytest.fixture(scope="module")
def engine():
    return OcrEngine(ocr_models())


@pytest.fixture
def offline(monkeypatch):
    def refuse(*_args, **_kwargs):
        raise AssertionError("network used")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)


@pytest.mark.parametrize(
    "ruled, change",
    [
        (True, lambda i: i),
        (False, lambda i: i),
        (True, lambda i: tilt(i, 4)[0]),
        (False, dim),
    ],
)
def test_real_recognition_offline(engine, offline, ruled, change):
    image = change(table(ruled)[0])
    before = image.copy()
    found = TableExtractor(engine).extract(image)
    assert values(found) == EXPECTED
    assert found.header_found
    assert np.array_equal(image, before)
    height, width = image.shape[:2]
    for row in found.rows:
        for x0, y0, x1, y1 in (row.x.source, row.y.source):
            assert -5 <= x0 < x1 <= width + 5 and -5 <= y0 < y1 <= height + 5


def test_engine_is_loaded_once(engine):
    engine.read(table()[0])
    loaded = engine._engine
    engine.read(table()[0])
    assert engine._engine is loaded


def test_blank_image(engine):
    blank = np.full((300, 400, 3), 255, np.uint8)
    found = TableExtractor(engine).extract(blank)
    assert found.rows == () and found.warnings


def test_application_start_does_not_load_ocr():
    code = (
        "import sys, xaydungso.app, xaydungso.worker;"
        "assert not {'rapidocr', 'onnxruntime', 'cv2'} & set(sys.modules)"
    )
    subprocess.run([sys.executable, "-c", code], check=True)


def test_onnxruntime_loads_after_pyqt():
    # PyQt6 ships its own MSVCP140.dll, a known cause of onnxruntime load failures.
    code = (
        "from PyQt6.QtWidgets import QApplication; app = QApplication([]);"
        "import onnxruntime, cv2; assert onnxruntime.get_available_providers()"
    )
    subprocess.run(
        [sys.executable, "-c", code],
        check=True,
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
    )
