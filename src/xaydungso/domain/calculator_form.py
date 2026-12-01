"""Calculator texts -> checked values -> results and their displayed form.

Nothing is guessed: a blank field is missing (never 0) and an ambiguous number is
refused. Each result appears as soon as the inputs it needs are valid.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, fields
from decimal import ROUND_HALF_UP, Decimal, localcontext

from xaydungso.domain import calculator as calc
from xaydungso.domain.coordinate_parser import AMBIGUOUS, parse_number

MAX_LENGTH = 15  # Characters; keeps every product within Decimal's precision.


@dataclass(frozen=True)
class FloorText:
    area: str = ""
    quantity: str = "1"
    height: str = ""


@dataclass(frozen=True)
class FormText:
    land: str = ""
    roof: str = ""
    base: str = ""
    floors: tuple[FloorText, ...] = (FloorText(),)


@dataclass(frozen=True)
class Problem:
    field: str  # A FormText or FloorText field name.
    floor: int | None  # 0-based group, None outside the floor list.
    message: str
    missing: bool = False  # Not typed yet, rather than wrong.


@dataclass(frozen=True)
class Results:
    """None: an input this value needs is missing or invalid."""

    max_density: Decimal | None = None
    max_building_area: Decimal | None = None
    building_area: Decimal | None = None
    total_floor_area: Decimal | None = None
    floor_count: int | None = None
    floor_area_ratio: Decimal | None = None
    building_density: Decimal | None = None
    total_height: Decimal | None = None

    @property
    def complete(self) -> bool:
        return all(getattr(self, f.name) is not None for f in fields(self))


@dataclass(frozen=True)
class Evaluation:
    results: Results
    problems: tuple[Problem, ...]
    warnings: tuple[str, ...]  # Reference limits exceeded.
    exceeded: frozenset[str]  # Names of the results over a limit.


def evaluate(form: FormText) -> Evaluation:
    problems: list[Problem] = []

    def number(name, text, floor=None, zero=False):
        value, message = _number(text, zero)
        if value is None:
            problems.append(Problem(name, floor, message, not text.strip()))
        return value

    def quantity(text, floor):
        text = text.strip()
        if re.fullmatch(r"[0-9]{1,3}", text) and int(text) > 0:
            return int(text)
        message = (
            "Số tầng phải là số nguyên từ 1 đến 999." if text else "Chưa nhập số tầng."
        )
        problems.append(Problem("quantity", floor, message, not text))
        return None

    land = number("land", form.land)
    areas, counts, heights = [], [], []
    for i, floor in enumerate(form.floors):
        areas.append(number("area", floor.area, i))
        counts.append(quantity(floor.quantity, i))
        heights.append(number("height", floor.height, i))
    roof = number("roof", form.roof, zero=True)
    base = number("base", form.base, zero=True)

    def known(*values):
        return all(value is not None for value in values)

    has_floors = bool(form.floors)
    density = calc.max_density(land) if known(land) else None
    limit = calc.max_building_area(land) if known(land) else None
    area = calc.building_area(areas) if has_floors and known(areas[0]) else None
    total = (
        calc.total_floor_area(areas, counts)
        if has_floors and known(*areas, *counts)
        else None
    )
    ratio = calc.floor_area_ratio(total, land) if known(total, land) else None
    results = Results(
        max_density=density,
        max_building_area=limit,
        building_area=area,
        total_floor_area=total,
        floor_count=calc.floor_count(counts) if has_floors and known(*counts) else None,
        floor_area_ratio=ratio,
        building_density=(
            calc.building_density(area, land) if known(area, land) else None
        ),
        total_height=(
            calc.total_height(heights, counts, roof, base)
            if has_floors and known(*heights, *counts, roof, base)
            else None
        ),
    )

    # Compare unrounded values: what is shown rounded may hide a small excess.
    warnings, exceeded = [], set()
    if known(area, limit) and area > limit:
        warnings.append(
            f"Diện tích xây dựng {format_area(area)} vượt diện tích xây dựng tối đa "
            f"{format_area(limit)} (mật độ tối đa {format_percent(density)})."
        )
        exceeded |= {"building_area", "building_density"}
    if known(ratio) and total > calc.MAX_FLOOR_AREA_RATIO * land:
        warnings.append(
            f"Hệ số sử dụng đất {format_ratio(ratio)} vượt giới hạn "
            f"{calc.MAX_FLOOR_AREA_RATIO} lần."
        )
        exceeded.add("floor_area_ratio")
    return Evaluation(results, tuple(problems), tuple(warnings), frozenset(exceeded))


def _number(text: str, zero: bool) -> tuple[Decimal | None, str]:
    text = text.strip()
    if not text:
        return None, "Chưa nhập."
    if len(text) > MAX_LENGTH:
        return None, f"Số quá dài (tối đa {MAX_LENGTH} ký tự)."
    parsed = parse_number(text)
    value, problem = parsed.value, parsed.problem
    if problem == AMBIGUOUS:
        if re.fullmatch(r"0[.,][0-9]{3}", text):  # 0.450 cannot be thousands.
            value, problem = Decimal(text.replace(",", ".")), ""
        else:
            problem += (
                " Nếu là số thập phân, thêm số 0 ở cuối (98.575 ghi 98.5750); "
                "nếu là hàng nghìn, bỏ dấu."
            )
    if problem:
        return None, problem
    if value < 0 or (value == 0 and not zero):
        return None, "Phải lớn hơn 0."
    return value, ""


def floor_names(counts: Sequence[str]) -> list[str]:
    """Tầng 1, Tầng 2–4…; Nhóm n once the floors cannot be counted."""
    names, first = [], 1
    for number, text in enumerate(counts, 1):
        text = text.strip()
        valid = re.fullmatch(r"[0-9]{1,3}", text) and int(text) > 0
        if first is None or not valid:
            names.append("Tầng 1" if number == 1 else f"Nhóm {number}")
            first = None
            continue
        last = first + int(text) - 1
        names.append(f"Tầng {first}" if last == first else f"Tầng {first}–{last}")
        first = last + 1
    return names


# Display. A dot marks the decimals, as in the worksheet; no thousands sign.


def _rounded(value: Decimal, places: int) -> str:
    with localcontext(prec=60):
        return f"{value.quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP):f}"


def _trimmed(value: Decimal) -> str:
    """At most three decimals, without trailing zeros."""
    return _rounded(value, 3).rstrip("0").rstrip(".")


def format_percent(value: Decimal) -> str:
    return _rounded(value, 2) + "%"


def format_area(value: Decimal) -> str:
    return _trimmed(value) + " m²"


def format_ratio(value: Decimal) -> str:
    return _rounded(value, 4)


def format_height(value: Decimal) -> str:
    return _trimmed(value) + " m"


# Result name, label, format: the order on screen and in the copied text.
ROWS = (
    ("max_density", "Mật độ xây dựng tối đa", format_percent),
    ("max_building_area", "Diện tích xây dựng tối đa", format_area),
    ("building_area", "Diện tích xây dựng", format_area),
    ("total_floor_area", "Tổng diện tích sàn", format_area),
    ("floor_count", "Số tầng", str),
    ("floor_area_ratio", "Hệ số sử dụng đất", format_ratio),
    ("building_density", "Mật độ xây dựng", format_percent),
    ("total_height", "Tổng chiều cao công trình", format_height),
)
EMPTY = "—"


def display(results: Results) -> dict[str, str]:
    shown = {}
    for name, _, formatted in ROWS:
        value = getattr(results, name)
        shown[name] = EMPTY if value is None else formatted(value)
    return shown


def clipboard_text(evaluation: Evaluation) -> str:
    shown = display(evaluation.results)
    lines = [f"{label}: {shown[name]}" for name, label, _ in ROWS]
    lines += [f"Lưu ý: {warning}" for warning in evaluation.warnings]
    return "\n".join(lines)
