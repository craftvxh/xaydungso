"""Boundaries needed by the use cases."""

from collections.abc import Sequence
from dataclasses import dataclass
from os import PathLike
from typing import Protocol

from xaydungso.domain.coordinates import CadCoordinate
from xaydungso.domain.records import Record, RecordData, RecordStatus


class NotificationError(RuntimeError):
    """A transport error with a credential-free, user-facing message."""


class RecordRepository(Protocol):
    def list(
        self, search: str = "", status: RecordStatus | None = None
    ) -> list[Record]: ...
    def get(self, record_id: int) -> Record: ...
    def save(self, data: RecordData, record_id: int | None = None) -> Record: ...
    def delete(self, record_id: int) -> None: ...


class TrackingExporter(Protocol):
    def export(self) -> None: ...


class CadError(RuntimeError):
    """An AutoCAD failure with a user-facing message (no paths or coordinates)."""


@dataclass(frozen=True)
class CadDocument:
    already_open: bool  # The user's own open drawing was reused.
    read_only: bool


class CadService(Protocol):
    def __enter__(self) -> "CadService": ...
    def __exit__(self, kind, error, trace) -> None: ...
    def connect(self) -> None: ...
    def open_document(self, path: str | PathLike) -> CadDocument: ...
    def check_location(self, coordinates: Sequence[CadCoordinate]) -> list[str]: ...
    def draw_polygon(self, coordinates: Sequence[CadCoordinate]) -> str: ...
    def zoom_to_coordinates(self, coordinates: Sequence[CadCoordinate]) -> None: ...
