"""Recognized text -> Decimal coordinates -> checks and output formats.

Parsing never repairs: a letter read for a digit, a lost decimal point or an odd
value is reported and left for the user to correct.
"""

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from statistics import median, median_low

from xaydungso.domain.coordinates import CoordinatePoint, to_cad


@dataclass(frozen=True)
class Parsed:
    value: Decimal | None
    problem: str = ""  # Why there is no value, or why it needs checking.


EMPTY = "Thiếu tọa độ."
NOT_NUMBER = "Không phải số: chỉ dùng chữ số và một dấu thập phân."
AMBIGUOUS = "Không rõ dấu thập phân hay dấu phân cách hàng nghìn."
SPACED = "Có khoảng trắng giữa các chữ số, hãy kiểm tra."


def parse_number(text: str) -> Parsed:
    """Accept only what has one reading; normalize the decimal separator."""
    text = text.strip()
    if not text:
        return Parsed(None, EMPTY)
    joined = re.sub(r"\s+", "", text)
    if not re.fullmatch(r"[0-9]+([.,][0-9]+)*", joined):
        return Parsed(None, NOT_NUMBER)
    separators = re.findall(r"[.,]", joined)
    parts = re.split(r"[.,]", joined)
    if not separators:
        number = joined
    elif len(separators) == 1:
        # "407.194" may be 407 thousand or 407 metres. "2314219.823" cannot be
        # grouped (a first group has at most three digits), so it is a decimal.
        if len(parts[1]) == 3 and len(parts[0]) <= 3:
            return Parsed(None, AMBIGUOUS)
        number = ".".join(parts)
    else:
        grouped, last = parts[:-1], separators[-1]
        # Thousands groups, then the other sign as decimal: 2.314.219,82
        regular = len(grouped[0]) <= 3 and all(len(p) == 3 for p in grouped[1:])
        if not regular or set(separators[:-1]) & {last} or len(set(separators)) != 2:
            return Parsed(None, AMBIGUOUS)
        number = "".join(grouped) + "." + parts[-1]
    # "2 314 219,82" is ordinary grouping; any other gap may hide a lost digit.
    whole = re.split(r"[.,]", text)[0]
    grouped = re.fullmatch(r"\d{1,3}(\s\d{3})+", whole) and not re.search(
        r"\s", text[len(whole) :]
    )
    odd = re.search(r"\s", text) and not grouped
    return Parsed(Decimal(number), SPACED if odd else "")


class Level(Enum):
    ERROR = "Lỗi"  # Blocks opening AutoCAD.
    WARNING = "Cảnh báo"  # The user may confirm after checking.


@dataclass(frozen=True)
class Issue:
    level: Level
    message: str
    row: int | None = None  # 0-based; None: the whole list.
    column: str = ""  # "x", "y" or both.


@dataclass(frozen=True)
class Checked:
    """`points` is empty unless every row has both coordinates."""

    points: tuple[CoordinatePoint, ...]
    issues: tuple[Issue, ...]

    @property
    def valid(self) -> bool:
        return bool(self.points) and not any(
            i.level is Level.ERROR for i in self.issues
        )


# Plausible VN-2000 metres; outside is only a warning.
X_RANGE = (Decimal(800_000), Decimal(2_700_000))
Y_RANGE = (Decimal(100_000), Decimal(1_100_000))
FAR_FACTOR = 10  # A side this many times the median side...
FAR_METRES = Decimal(200)  # ...and at least this long is reported.


def check_rows(rows: Sequence[tuple[str, str]]) -> Checked:
    """Validate (x text, y text) rows in order; nothing is reordered or removed."""
    issues: list[Issue] = []
    parsed = []
    for number, (x_text, y_text) in enumerate(rows):
        pair = {}
        for column, text in (("x", x_text), ("y", y_text)):
            result = parse_number(text)
            pair[column] = result.value
            if result.problem:
                level = Level.WARNING if result.value is not None else Level.ERROR
                issues.append(Issue(level, result.problem, number, column))
        parsed.append(pair)
    for column, limits in (("x", X_RANGE), ("y", Y_RANGE)):
        issues += _column_issues(parsed, column, limits)
    issues += _separator_issues(rows)
    if len(rows) < 3:
        issues.append(Issue(Level.ERROR, "Cần ít nhất 3 điểm tọa độ."))
    if not rows or any(value is None for pair in parsed for value in pair.values()):
        return Checked((), tuple(issues))
    points = tuple(
        CoordinatePoint(i, pair["x"], pair["y"]) for i, pair in enumerate(parsed, 1)
    )
    issues += _shape_issues(points)
    return Checked(points, tuple(issues))


def _decimals(value: Decimal) -> int:
    return max(0, -value.as_tuple().exponent)


def _column_issues(parsed, column, limits) -> list[Issue]:
    issues = []
    values = [(i, p[column]) for i, p in enumerate(parsed) if p[column] is not None]
    if not values:
        return issues
    name = column.upper()
    outside = [i for i, v in values if not limits[0] <= v <= limits[1]]
    if len(outside) == len(values):
        issues.append(
            Issue(
                Level.WARNING,
                f"Cột {name} nằm ngoài khoảng thường gặp. Hãy kiểm tra cột X, Y.",
                None,
                column,
            )
        )
    else:
        issues += [
            Issue(Level.WARNING, "Giá trị khác thường.", i, column) for i in outside
        ]
    for measure, text in (
        (_decimals, "Số chữ số thập phân khác các điểm còn lại."),
        (lambda v: len(str(int(v))), "Số chữ số phần nguyên khác các điểm còn lại."),
    ):
        counts = Counter(measure(v) for _, v in values)
        common, votes = counts.most_common(1)[0]
        if votes * 2 > len(values):
            issues += [
                Issue(Level.WARNING, text, i, column)
                for i, v in values
                if measure(v) != common
            ]
    return issues


def _separator_issues(rows) -> list[Issue]:
    last = set()
    for row in rows:
        for text in row:
            found = re.findall(r"[.,]", text)
            if found and parse_number(text).value is not None:
                last.add(found[-1])
    if len(last) > 1:
        return [
            Issue(Level.WARNING, "Bảng dùng lẫn cả dấu chấm và dấu phẩy thập phân.")
        ]
    return []


def _shape_issues(points) -> list[Issue]:
    issues = []
    seen: dict[tuple, int] = {}
    for i, point in enumerate(points):
        key = point.x, point.y
        if key in seen:
            closing = i == len(points) - 1 and seen[key] == 0 and len(points) > 3
            text = (
                "Điểm cuối lặp lại điểm đầu. Đường bao đã tự khép kín nên có thể "
                "xóa dòng này."
                if closing
                else f"Trùng tọa độ với điểm {seen[key] + 1}."
            )
            issues.append(Issue(Level.WARNING, text, i, "xy"))
        else:
            seen[key] = i
    if len(points) >= 3 and len(seen) < 3:
        issues.append(Issue(Level.ERROR, "Cần ít nhất 3 điểm khác nhau."))
        return issues
    xs, ys = median(p.x for p in points), median(p.y for p in points)
    sides = [
        _distance(a, b) for a, b in zip(points, points[1:] + points[:1], strict=True)
    ]
    usual = median_low(s for s in sides if s) if any(sides) else Decimal(0)
    limit = max(FAR_METRES, FAR_FACTOR * usual)
    for i, point in enumerate(points):
        off = ((point.x - xs) ** 2 + (point.y - ys) ** 2).sqrt()
        if min(sides[i - 1], sides[i]) > limit or off > max(limit, 5 * FAR_METRES):
            issues.append(
                Issue(Level.WARNING, "Điểm nằm xa bất thường so với thửa.", i, "xy")
            )
    crossing = _crossing(points)
    if crossing:
        a, b = crossing
        issues.append(
            Issue(
                Level.WARNING,
                f"Đường bao tự cắt (cạnh {a + 1} và cạnh {b + 1}). Hãy kiểm tra số "
                "liệu và thứ tự điểm.",
            )
        )
    return issues


def _distance(a, b) -> Decimal:
    return ((a.x - b.x) ** 2 + (a.y - b.y) ** 2).sqrt()


def _side(a, b, c) -> int:
    value = (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)
    return (value > 0) - (value < 0)


def _between(a, b, c) -> bool:
    return min(a.x, b.x) <= c.x <= max(a.x, b.x) and min(a.y, b.y) <= c.y <= max(
        a.y, b.y
    )


def _meet(a, b, c, d) -> bool:
    s1, s2, s3, s4 = _side(a, b, c), _side(a, b, d), _side(c, d, a), _side(c, d, b)
    if s1 != s2 and s3 != s4:
        return True
    return (
        (s1 == 0 and _between(a, b, c))
        or (s2 == 0 and _between(a, b, d))
        or (s3 == 0 and _between(c, d, a))
        or (s4 == 0 and _between(c, d, b))
    )


def _crossing(points) -> tuple[int, int] | None:
    """First two non-adjacent sides that touch, in exact Decimal arithmetic."""
    outline = list(points)
    # A repeated closing point is not a crossing.
    if len(outline) > 3 and (outline[0].x, outline[0].y) == (
        outline[-1].x,
        outline[-1].y,
    ):
        outline.pop()
    count = len(outline)
    for i in range(count):
        for j in range(i + 1, count):
            if j == i + 1 or (i == 0 and j == count - 1):
                continue
            a, b = outline[i], outline[(i + 1) % count]
            c, d = outline[j], outline[(j + 1) % count]
            if _meet(a, b, c, d):
                return i, j
    return None


# Output


def clipboard_text(points: Sequence[CoordinatePoint]) -> str:
    """One AutoCAD line, "PL Y,X Y,X ...", ending on the first point again.

    Digits exactly as confirmed. A list that already closes is not closed twice.
    """
    vertices = [f"{x:f},{y:f}" for x, y in to_cad(points)]
    if (points[0].x, points[0].y) != (points[-1].x, points[-1].y):
        vertices.append(vertices[0])
    return " ".join(["PL", *vertices])
