"""Construction calculator: the formulas of worksheet `tinhtoan`, in Decimal.

Reference rules only, not a legal compliance engine: see .claude/docs/calculator.md.
"""

from collections.abc import Sequence
from decimal import Decimal

# Worksheet table 2.8: (lot area in m², maximum density in %).
DENSITY_TABLE = tuple(
    (Decimal(area), Decimal(density))
    for area, density in (
        (90, 100),
        (100, 90),
        (200, 70),
        (300, 60),
        (500, 50),
        (1000, 40),
    )
)
MAX_FLOOR_AREA_RATIO = Decimal(7)  # Worksheet note under table 2.8.


def max_density(land: Decimal) -> Decimal:
    """Percent: linear between table points, constant outside the table."""
    if land <= DENSITY_TABLE[0][0]:
        return DENSITY_TABLE[0][1]
    for (area, density), (next_area, next_density) in zip(
        DENSITY_TABLE, DENSITY_TABLE[1:]
    ):
        if land <= next_area:
            change = (next_density - density) * (land - area)
            return density + change / (next_area - area)
    return DENSITY_TABLE[-1][1]


def max_building_area(land: Decimal) -> Decimal:
    """From the unrounded density, as the worksheet does."""
    return land * max_density(land) / 100


def building_area(areas: Sequence[Decimal]) -> Decimal:
    """MVP assumption: the first floor's area is the building area."""
    return areas[0]


def total_floor_area(areas: Sequence[Decimal], counts: Sequence[int]) -> Decimal:
    return _weighted(areas, counts)


def floor_count(counts: Sequence[int]) -> int:
    return sum(counts)


def floor_area_ratio(total_area: Decimal, land: Decimal) -> Decimal:
    return total_area / land


def building_density(area: Decimal, land: Decimal) -> Decimal:
    """Percent."""
    return area * 100 / land


def total_height(
    heights: Sequence[Decimal], counts: Sequence[int], roof: Decimal, base: Decimal
) -> Decimal:
    return _weighted(heights, counts) + roof + base


def _weighted(values: Sequence[Decimal], counts: Sequence[int]) -> Decimal:
    pairs = zip(values, counts, strict=True)
    return sum((value * count for value, count in pairs), Decimal(0))
