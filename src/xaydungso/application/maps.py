"""DWG map use cases: registered paths, the default map and opening in AutoCAD."""

import ctypes
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from xaydungso.application.ports import CadDocument, CadService
from xaydungso.domain.maps import Map, MapStatus, clean_name, clean_path, path_key
from xaydungso.domain.records import ValidationError


class MapRepository(Protocol):
    def create(self, name: str, path: str) -> Map: ...
    def get_by_id(self, map_id: int) -> Map: ...
    def get_all(self) -> list[Map]: ...
    def update(self, map_id: int, name: str, path: str) -> Map: ...
    def delete(self, map_id: int) -> None: ...
    def search(self, text: str) -> list[Map]: ...
    def get_default(self) -> Map | None: ...
    def set_default(self, map_id: int) -> Map: ...


@dataclass(frozen=True)
class MapItem:
    map: Map
    status: MapStatus


def file_status(path: str) -> MapStatus:
    try:
        file = Path(path)
        if file.is_dir():
            return MapStatus.MISSING
        with file.open("rb"):  # Also tests the read permission.
            return MapStatus.AVAILABLE
    except PermissionError:
        return MapStatus.DENIED
    except (OSError, ValueError):
        return MapStatus.MISSING


def long_path(path: str) -> str:
    """Expand 8.3 names (CRAFTX~1), so one file cannot be listed twice."""
    expand = ctypes.windll.kernel32.GetLongPathNameW
    size = expand(ctypes.c_wchar_p(path), None, 0)  # 0: not found.
    buffer = ctypes.create_unicode_buffer(size or 1)
    return buffer.value if size and expand(path, buffer, size) else path


class MapService:
    def __init__(self, repository: MapRepository, cad: Callable[[], CadService]):
        self.repository = repository
        self.cad = cad

    def list(self, search: str = "") -> list[MapItem]:
        if search.strip():
            maps = self.repository.search(search)
        else:
            maps = self.repository.get_all()
        return [MapItem(item, file_status(item.path)) for item in maps]

    def get(self, map_id: int) -> Map:
        return self.repository.get_by_id(map_id)

    def get_default(self) -> Map | None:
        return self.repository.get_default()

    def create(self, name: str, path: str) -> Map:
        return self.repository.create(clean_name(name), self._existing(path))

    def update(self, map_id: int, name: str, path: str) -> Map:
        name, path = clean_name(name), clean_path(path)
        # Renaming must stay possible while the file is moved or offline.
        if path_key(path) != path_key(self.repository.get_by_id(map_id).path):
            path = self._existing(path)
        return self.repository.update(map_id, name, path)

    def delete(self, map_id: int) -> None:
        """Remove the entry only; the DWG file is never touched."""
        self.repository.delete(map_id)

    def set_default(self, map_id: int) -> Map:
        return self.repository.set_default(map_id)

    def open(self, map_id: int) -> CadDocument:
        """Show the map in AutoCAD without drawing anything."""
        path = self.existing_path(map_id)
        with self.cad() as cad:
            cad.connect()
            return cad.open_document(path)

    def existing_path(self, map_id: int) -> str:
        """The stored path, checked again on disk right before use."""
        return self._existing(self.repository.get_by_id(map_id).path)

    @staticmethod
    def _existing(path: str) -> str:
        path = clean_path(path)
        status = file_status(path)
        if status is not MapStatus.AVAILABLE:
            raise ValidationError(f"{status.value}. Hãy kiểm tra đường dẫn bản đồ.")
        return long_path(path)
