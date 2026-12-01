"""Cadastral coordinates, kept apart from the AutoCAD axis order."""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class CoordinatePoint:
    """One boundary point as printed: X is northing, Y is easting (metres)."""

    index: int
    x: Decimal
    y: Decimal


CadCoordinate = tuple[Decimal, Decimal]


def to_cad(points: Iterable[CoordinatePoint]) -> list[CadCoordinate]:
    """AutoCAD (x, y) is cadastral (Y, X); point order and digits are unchanged."""
    return [(point.y, point.x) for point in points]
