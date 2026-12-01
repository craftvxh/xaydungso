"""Find the coordinate table in recognized text, from text positions only.

Works the same with or without table rules. Nothing here changes a digit: cells
keep the recognized text, and every doubt becomes a reason shown to the user.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from statistics import median

MIN_CONFIDENCE = 0.97  # Below this a cell is always marked for checking.

Box = tuple[float, float, float, float]  # x0, y0, x1, y1


@dataclass(frozen=True)
class TextItem:
    text: str
    confidence: float
    box: Box  # In the straightened image, where rows are level.
    source: Box  # In the image the user gave.


@dataclass(frozen=True)
class Cell:
    """`text` is what was recognized, `readings` every distinct reading of it."""

    text: str = ""
    confidence: float = 0.0
    box: Box | None = None
    source: Box | None = None
    readings: tuple[str, ...] = ()
    reasons: tuple[str, ...] = ()

    @property
    def suspicious(self) -> bool:
        return bool(self.reasons)


@dataclass(frozen=True)
class Row:
    index: int
    x: Cell
    y: Cell
    centre: float = 0.0
    label: str = ""  # Printed point number, as recognized.


@dataclass(frozen=True)
class Table:
    rows: tuple[Row, ...] = ()
    warnings: tuple[str, ...] = ()
    header_found: bool = False


POOR_SHARE = 0.1  # This share of doubtful cells casts doubt on the whole image.

MISSING = "Không đọc được ô này."
LOW = "Độ tin cậy thấp."
CONFLICT = "Các lần đọc cho kết quả khác nhau."
ONE_PASS = "Chỉ một lần đọc thấy ô này."
POOR = "Ảnh khó đọc: cần đối chiếu mọi ô với ảnh gốc."
NO_HEADER = (
    "Không thấy tiêu đề cột X, Y. Cột được đoán theo độ lớn của số: hãy kiểm tra kỹ."
)
SWAPPED = "Giá trị cột X nhỏ hơn cột Y. Hãy kiểm tra thứ tự cột X, Y."

# Headings only: letters of the same shape that the recognizer may return.
AXIS_SHAPES = {
    "X": "Xx×✕ΧχХх",
    "Y": "YyΥγУуҮү¥",
}
# One X or Y standing alone: "X", "X(m)", "Tọa độ X (m)".
AXIS = re.compile(
    r"(?<!\w)(?:(?P<X>[%s])|(?P<Y>[%s]))(?=$|[^\w]|m\b|_)"
    % (AXIS_SHAPES["X"], AXIS_SHAPES["Y"])
)


def compact(text: str) -> str:
    return re.sub(r"\s+", "", text)


def _is_value(text: str) -> bool:
    """Looks like a coordinate: mostly digits, at least five of them."""
    text = compact(text)
    digits = sum(c.isdigit() for c in text)
    return digits >= 5 and digits >= 0.7 * len(text)


def _height(item: TextItem) -> float:
    return item.box[3] - item.box[1]


def _cx(box: Box) -> float:
    return (box[0] + box[2]) / 2


def _cy(box: Box) -> float:
    return (box[1] + box[3]) / 2


def _slice(item: TextItem, start: int, end: int) -> TextItem:
    """Part of a text line, its box estimated from the character positions."""

    def cut(box):
        width = (box[2] - box[0]) / len(item.text)
        return (box[0] + width * start, box[1], box[0] + width * end, box[3])

    return replace(
        item, text=item.text[start:end], box=cut(item.box), source=cut(item.source)
    )


def _split(item: TextItem) -> list[TextItem]:
    """Two cells read as one line. A thousands space is not a cell border."""
    parts = list(re.finditer(r"\S+", item.text))
    values = [p for p in parts if _is_value(p.group())]
    if len(values) < 2:
        return [item]
    return [_slice(item, p.start(), p.end()) for p in parts]


@dataclass(frozen=True)
class _Header:
    x: float
    y: float
    top: float
    bottom: float
    height: float


def _headers(items: Sequence[TextItem]) -> list[_Header]:
    """X/Y heading pairs on one line, in reading order."""
    axes = []
    for item in items:
        if _is_value(item.text) or len(item.text) > 40:
            continue
        matches = list(AXIS.finditer(item.text))
        if not 1 <= len(matches) <= 2:
            continue
        for match in matches:
            # A line holding one heading is centred on its column; with two, use
            # where each letter stands.
            part = _slice(item, *match.span()) if len(matches) > 1 else item
            axes.append((match.lastgroup, part))
    found, used = [], set()
    for i, (name, item) in enumerate(axes):
        if i in used:
            continue
        best = None
        for j, (other, partner) in enumerate(axes):
            level = abs(_cy(item.box) - _cy(partner.box)) < 0.8 * _height(item)
            if j == i or j in used or other == name or not level:
                continue
            distance = abs(_cx(item.box) - _cx(partner.box))
            if best is None or distance < best[0]:
                best = distance, j, partner
        if best is None:
            continue
        used |= {i, best[1]}
        pair = {name: item.box, axes[best[1]][0]: best[2].box}
        boxes = list(pair.values())
        found.append(
            _Header(
                _cx(pair["X"]),
                _cx(pair["Y"]),
                min(b[1] for b in boxes),
                max(b[3] for b in boxes),
                _height(item),
            )
        )
    # Reading order: blocks on one level from left to right, then downwards.
    found.sort(key=lambda h: h.top)
    ordered: list[list[_Header]] = []
    for header in found:
        if ordered and header.top - ordered[-1][0].top < 2 * header.height:
            ordered[-1].append(header)
        else:
            ordered.append([header])
    return [h for level in ordered for h in sorted(level, key=lambda h: h.x + h.y)]


def _columns(items: Sequence[TextItem]) -> list[list[TextItem]]:
    """Values that overlap horizontally belong to one column, left to right."""
    columns: list[list[TextItem]] = []
    for item in sorted(items, key=lambda i: _cx(i.box)):
        if columns:
            centre = median(_cx(i.box) for i in columns[-1])
            width = median(i.box[2] - i.box[0] for i in columns[-1])
            if abs(_cx(item.box) - centre) < 0.5 * width:
                columns[-1].append(item)
                continue
        columns.append([item])
    return columns


def _cell(item: TextItem | None) -> Cell:
    if item is None:
        return Cell(reasons=(MISSING,))
    low = (LOW,) if item.confidence < MIN_CONFIDENCE else ()
    return Cell(
        item.text.strip(), item.confidence, item.box, item.source, (item.text,), low
    )


def _pair(xs, ys, labels) -> list[Row]:
    """Match the two columns by level; a lone value keeps its row."""
    entries = sorted(
        [("x", i) for i in xs] + [("y", i) for i in ys], key=lambda e: _cy(e[1].box)
    )
    rows: list[dict] = []
    for name, item in entries:
        centre = _cy(item.box)
        if rows and name not in rows[-1]:
            (other,) = rows[-1].values()
            near = abs(_cy(other.box) - centre) < 0.6 * max(
                _height(other), _height(item)
            )
            if near:
                rows[-1][name] = item
                continue
        rows.append({name: item})
    result = []
    for row in rows:
        centre = sum(_cy(i.box) for i in row.values()) / len(row)
        height = max(_height(i) for i in row.values())
        left = min(i.box[0] for i in row.values())
        label = ""
        for item in labels:
            level = abs(_cy(item.box) - centre) < 0.6 * height
            if level and item.box[0] < left and item.box[2] < left + height:
                label = item.text.strip()
        result.append(Row(0, _cell(row.get("x")), _cell(row.get("y")), centre, label))
    return result


def _until_gap(rows: list[Row]) -> list[Row]:
    """Stop where the table ends: numbers far below belong to something else."""
    if len(rows) < 3:
        return rows
    gaps = [b.centre - a.centre for a, b in zip(rows, rows[1:], strict=False)]
    # One unread row makes a double gap inside the table, so allow for two.
    limit = 3.5 * median(gaps)
    for i, gap in enumerate(gaps):
        if gap > limit:
            return rows[: i + 1]
    return rows


def read_table(items: Sequence[TextItem]) -> Table:
    """The coordinate rows of one recognition pass."""
    items = [part for item in items for part in _split(item) if part.text.strip()]
    values = [i for i in items if _is_value(i.text)]
    labels = [i for i in items if re.fullmatch(r"\W*\w{1,4}\W*", i.text.strip())]
    labels = [i for i in labels if not _is_value(i.text)]
    headers = _headers(items)
    rows: list[Row] = []
    for header in headers:
        below = [
            h.top
            for h in headers
            if h.top > header.bottom
            and min(h.x, h.y) < max(header.x, header.y)
            and min(header.x, header.y) < max(h.x, h.y)
        ]
        end = min(below, default=float("inf"))
        inside = [i for i in values if header.bottom - 1 < _cy(i.box) < end]
        columns = _columns(inside)
        if not columns:
            continue

        def nearest(target, columns=columns):
            return min(
                columns, key=lambda c: abs(median(_cx(i.box) for i in c) - target)
            )

        xs, ys = nearest(header.x), nearest(header.y)
        if xs is ys:
            # Only one of the two columns was read at all.
            xs, ys = (
                (xs, [])
                if abs(_cx(xs[0].box) - header.x) < abs(_cx(xs[0].box) - header.y)
                else ([], ys)
            )
        rows += _until_gap(_pair(xs, ys, labels))
    warnings = []
    if not headers and values:
        warnings.append(NO_HEADER)
        rows = _without_header(values, labels)
    rows = [replace(row, index=i) for i, row in enumerate(rows, 1)]
    return Table(tuple(rows), tuple(warnings), bool(headers))


def _integer_digits(text: str) -> int:
    return len(re.split(r"[.,]", compact(text))[0])


def _without_header(values, labels) -> list[Row]:
    columns = sorted(_columns(values), key=len, reverse=True)[:2]
    if len(columns) < 2:
        return []
    size = [median(_integer_digits(i.text) for i in c) for c in columns]
    # VN-2000: northings (X) have more integer digits than eastings (Y). When they
    # do not, keep the printed order; the warning asks for a check either way.
    if size[0] == size[1]:
        columns.sort(key=lambda c: median(_cx(i.box) for i in c))
    elif size[0] < size[1]:
        columns.reverse()
    return _until_gap(_pair(columns[0], columns[1], labels))


def _merge_cell(cells: list[Cell], passes: int) -> Cell:
    """Compare readings of one cell; the first pass wins, any doubt is marked."""
    read = [c for c in cells if c.text]
    if not read:
        return Cell(reasons=(MISSING,))
    first = read[0]
    readings = tuple(dict.fromkeys(compact(c.text) for c in read))
    reasons = []
    if len(readings) > 1:
        reasons.append(CONFLICT)
    if len(read) < passes:
        reasons.append(ONE_PASS if len(read) == 1 else MISSING)
    if min(c.confidence for c in read) < MIN_CONFIDENCE:
        reasons.append(LOW)
    return replace(first, readings=readings, reasons=tuple(reasons))


def add_reading(cell: Cell, text: str, confidence: float) -> Cell:
    """Compare a cell with one more reading of it. The shown text never changes."""
    text = compact(text)
    reasons = list(cell.reasons)
    if text not in cell.readings and CONFLICT not in reasons:
        reasons.append(CONFLICT)
    if confidence < MIN_CONFIDENCE and LOW not in reasons:
        reasons.append(LOW)
    readings = tuple(dict.fromkeys((*cell.readings, text))) if text else cell.readings
    return replace(cell, readings=readings, reasons=tuple(reasons))


def distrust(table: Table, poor: bool) -> Table:
    """Mark every cell of an image that reads badly.

    All passes can agree on the same wrong digit when the image has lost it, so
    trouble elsewhere in the table is the only sign of it.
    """
    cells = [cell for row in table.rows for cell in (row.x, row.y)]
    doubtful = sum(cell.suspicious for cell in cells)
    if not cells or not (poor or doubtful > POOR_SHARE * len(cells)):
        return table

    def mark(cell):
        return replace(cell, reasons=cell.reasons or (POOR,))

    rows = tuple(replace(r, x=mark(r.x), y=mark(r.y)) for r in table.rows)
    return replace(table, rows=rows, warnings=(*table.warnings, POOR))


def merge_tables(tables: Sequence[Table]) -> Table:
    """Combine recognition passes of the same image (most trusted first)."""
    tables = [t for t in tables if t.rows]
    if not tables:
        return Table()
    # Passes are compared by position, so a row missed by one cannot shift others.
    merged: list[list[Row | None]] = [[row] for row in tables[0].rows]
    for number, table in enumerate(tables[1:], 1):
        for group in merged:
            group.append(None)
        for row in table.rows:
            match = next((g for g in merged if _same_row(g, row)), None)
            if match is not None and match[number] is None:
                match[number] = row
            else:
                place = _place(merged, row)
                merged.insert(place, [None] * number + [row])
    passes = len(tables)
    rows = []
    for index, group in enumerate(merged, 1):
        present = [r for r in group if r is not None]
        rows.append(
            Row(
                index,
                _merge_cell([r.x if r else Cell() for r in group], passes),
                _merge_cell([r.y if r else Cell() for r in group], passes),
                present[0].centre,
                next((r.label for r in present if r.label), ""),
            )
        )
    warnings = list(tables[0].warnings)
    if any(t.header_found != tables[0].header_found for t in tables):
        warnings.append("Các lần đọc không thống nhất về tiêu đề cột. Hãy kiểm tra kỹ.")
    sizes = [
        (_integer_digits(r.x.text), _integer_digits(r.y.text))
        for r in rows
        if r.x.text and r.y.text
    ]
    if sizes and median(s[0] for s in sizes) < median(s[1] for s in sizes):
        warnings.append(SWAPPED)
    warnings += _label_warnings(rows)
    return Table(tuple(rows), tuple(dict.fromkeys(warnings)), tables[0].header_found)


def _anchors(row: Row) -> list[Box]:
    return [c.box for c in (row.x, row.y) if c.box is not None]


def _same_row(group, row) -> bool:
    for other in group:
        if other is None:
            continue
        for a in _anchors(other):
            for b in _anchors(row):
                level = abs(_cy(a) - _cy(b)) < 0.5 * max(a[3] - a[1], b[3] - b[1])
                if level and a[0] < b[2] and b[0] < a[2]:
                    return True
    return False


def _place(merged, row) -> int:
    """Where an extra row goes: before the first row of its block below it."""
    last = len(merged)
    for i, group in enumerate(merged):
        other = next(r for r in group if r is not None)
        same_block = any(
            a[0] < b[2] and b[0] < a[2] for a in _anchors(other) for b in _anchors(row)
        )
        if same_block:
            if other.centre > row.centre:
                return i
            last = i + 1
    return last


def _label_warnings(rows) -> list[str]:
    numbers = [int(r.label) for r in rows if r.label.isdecimal()]
    if len(numbers) < 0.6 * len(rows):
        return []
    for a, b in zip(numbers, numbers[1:], strict=False):
        # A boundary list may close by repeating its first point.
        if b != a + 1 and b != numbers[0]:
            return [
                f"Số thứ tự điểm không liên tục ({a} → {b}). "
                "Có thể thiếu hoặc sai thứ tự hàng."
            ]
    return []
