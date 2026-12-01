"""Parsing, checks and output of coordinates."""

from decimal import Decimal

import pytest

from xaydungso.domain.coordinate_parser import (
    Level,
    check_rows,
    clipboard_text,
    parse_number,
)

ROWS = [
    ("2314219.82", "407194.90"),
    ("2314202.93", "407196.10"),
    ("2314202.41", "407191.63"),
    ("2314219.48", "407190.28"),
]


@pytest.mark.parametrize(
    "text, value",
    [
        ("407194.90", "407194.90"),
        ("407194,90", "407194.90"),
        (" 407194.90 ", "407194.90"),
        ("2314219.823", "2314219.823"),
        ("2314219,8231", "2314219.8231"),
        ("2.314.219,82", "2314219.82"),
        ("2,314,219.82", "2314219.82"),
        ("2 314 219,82", "2314219.82"),
        ("407194", "407194"),
        ("407194.00", "407194.00"),
        ("123456789.123456789", "123456789.123456789"),
    ],
)
def test_numbers(text, value):
    parsed = parse_number(text)
    assert str(parsed.value) == value  # Digits and trailing zeros exactly.
    assert parsed.problem == ""


@pytest.mark.parametrize(
    "text",
    [
        "",
        "  ",
        "4O7194.90",
        "407l94.90",
        "407194.9o",
        "-407194.90",
        "+1",
        "407194.",
        ".90",
        "407194..90",
        "407194.,90",
        "4e5",
        "NaN",
        "Infinity",
        "٤٠٧١٩٤",
        "４０７",
        "407.194",  # Thousands or decimal?
        "407,194",
        "2.314.219",
        "2.31.219,82",
        "2314.219,82",
        "2,314.219,82",
        "1_000.5",
    ],
)
def test_refused_not_repaired(text):
    parsed = parse_number(text)
    assert parsed.value is None and parsed.problem


@pytest.mark.parametrize("text", ["4071 94.90", "407194. 90", "407194 .90"])
def test_odd_spaces_need_checking(text):
    parsed = parse_number(text)
    assert parsed.value == Decimal("407194.90") and "khoảng trắng" in parsed.problem


def issues(rows, level=None):
    found = check_rows(rows).issues
    return [i for i in found if level is None or i.level is level]


def test_valid_rows():
    checked = check_rows(ROWS)
    assert checked.valid and checked.issues == ()
    assert [p.index for p in checked.points] == [1, 2, 3, 4]
    assert [(str(p.x), str(p.y)) for p in checked.points] == ROWS


def test_output_formats():
    points = check_rows(ROWS).points
    expected = (
        "PL 407194.90,2314219.82 407196.10,2314202.93 "
        "407191.63,2314202.41 407190.28,2314219.48 407194.90,2314219.82"
    )
    assert clipboard_text(points) == expected
    # A printed list that repeats its first point gives the same command.
    closed = check_rows([*ROWS, ROWS[0]]).points
    assert clipboard_text(closed) == expected
    same_value = check_rows([*ROWS, ("2314219.820", "407194.90")]).points
    assert clipboard_text(same_value).split()[-1] == "407194.90,2314219.820"
    assert len(clipboard_text(same_value).split()) == 6


def test_output_matches_the_approved_example():
    expected = (
        "PL 408462.29,2314910.80 408462.90,2314899.49 408463.43,2314889.68 "
        "408451.74,2314889.45 408446.15,2314892.60 408444.29,2314902.29 "
        "408443.01,2314908.92 408462.29,2314910.80"
    )
    rows = [tuple(p.split(",")[::-1]) for p in expected.split()[1:-1]]
    assert clipboard_text(check_rows(rows).points) == expected


def test_output_never_uses_exponent_or_rounds():
    rows = [("1000000", "500000"), ("1000000.1000000000", "500001"), ("1000001", "5E1")]
    assert not check_rows(rows).valid
    rows[2] = ("1000001", "500000.10")
    text = clipboard_text(check_rows(rows).points)
    assert text.split()[1] == "500000,1000000"
    assert text.split()[2] == "500001,1000000.1000000000"


def test_order_is_kept():
    rows = ROWS[::-1]
    points = check_rows(rows).points
    assert [(str(p.x), str(p.y)) for p in points] == rows


@pytest.mark.parametrize("rows", [[], ROWS[:1], ROWS[:2]])
def test_too_few_points(rows):
    checked = check_rows(rows)
    assert not checked.valid and any("3 điểm" in i.message for i in checked.issues)


@pytest.mark.parametrize("column", [0, 1])
@pytest.mark.parametrize("bad", ["", "abc", "407.194"])
def test_bad_cell_blocks_and_is_located(column, bad):
    rows = [list(r) for r in ROWS]
    rows[2][column] = bad
    checked = check_rows(rows)
    assert not checked.valid and checked.points == ()
    [error] = [i for i in checked.issues if i.level is Level.ERROR]
    assert (error.row, error.column) == (2, "xy"[column])


def test_duplicate_point_warns():
    rows = [*ROWS[:2], ROWS[0], *ROWS[2:]]
    [found] = [i for i in issues(rows) if "Trùng" in i.message]
    assert found.level is Level.WARNING and found.row == 2 and "điểm 1" in found.message


def test_closing_point_is_explained_not_removed():
    rows = [*ROWS, ROWS[0]]
    checked = check_rows(rows)
    assert len(checked.points) == 5 and checked.valid
    [found] = checked.issues
    assert "lặp lại điểm đầu" in found.message and found.row == 4


def test_all_points_equal():
    assert not check_rows([ROWS[0]] * 4).valid


def test_different_decimals_warn():
    rows = [*ROWS[:3], ("2314219.4", ROWS[3][1])]
    [found] = issues(rows)
    assert found.row == 3 and found.column == "x" and "thập phân" in found.message


def test_lost_decimal_point_warns_and_is_not_fixed():
    rows = [*ROWS[:3], (ROWS[3][0], "40719028")]
    checked = check_rows(rows)
    messages = [i.message for i in checked.issues if i.row == 3]
    assert any("phần nguyên" in m for m in messages)
    assert str(checked.points[3].y) == "40719028"


def test_swapped_columns_warn():
    found = issues([(y, x) for x, y in ROWS])
    assert {i.column for i in found if i.row is None} == {"x", "y"}


def test_far_point_warns():
    rows = [*ROWS[:2], ("2324202.41", ROWS[2][1]), ROWS[3]]
    assert any(i.row == 2 and "xa bất thường" in i.message for i in issues(rows))


def test_wrong_digit_in_one_point_of_long_list_warns():
    rows = [(f"23142{i:02d}.00", f"4071{i:02d}.00") for i in range(10, 22)]
    rows[5] = ("2314215.00", "417115.00")
    assert [i.row for i in issues(rows) if "xa" in i.message] == [5]


def test_large_parcel_does_not_warn():
    rows = [
        ("2314000.00", "407000.00"),
        ("2314000.00", "407900.00"),
        ("2313300.00", "407900.00"),
        ("2313300.00", "407000.00"),
    ]
    assert issues(rows) == []


def test_mixed_separators_warn():
    rows = [*ROWS[:3], (ROWS[3][0].replace(".", ","), ROWS[3][1])]
    checked = check_rows(rows)
    assert checked.valid and any("lẫn" in i.message for i in checked.issues)


def test_self_intersection_warns_and_keeps_order():
    rows = [ROWS[0], ROWS[2], ROWS[1], ROWS[3]]
    checked = check_rows(rows)
    assert any("tự cắt" in i.message for i in checked.issues)
    assert [(str(p.x), str(p.y)) for p in checked.points] == rows


@pytest.mark.parametrize("closed", [False, True])
def test_concave_outline_is_not_a_crossing(closed):
    rows = [
        ("2314000.00", "407000.00"),
        ("2314000.00", "407040.00"),
        ("2314040.00", "407040.00"),
        ("2314010.00", "407020.00"),
        ("2314040.00", "407000.00"),
    ]
    rows += rows[:1] * closed
    assert not any("tự cắt" in i.message for i in issues(rows))


def test_crossing_uses_exact_arithmetic():
    # The last corner misses a side by 0.0000001 m, below double precision here.
    base = [
        ("2314000.0000000", "407000.0000000"),
        ("2314000.0000000", "407010.0000000"),
    ]
    tip = [("2314010.0000000", "407010.0000000"), ("2314010.0000000", "407000.0000000")]
    clear = [*base, tip[0], ("2314000.0000001", "407005.0000000"), tip[1]]
    touch = [*base, tip[0], ("2314000.0000000", "407005.0000000"), tip[1]]
    assert not any("tự cắt" in i.message for i in issues(clear))
    assert any("tự cắt" in i.message for i in issues(touch))
