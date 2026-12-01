"""DWG maps the user registered; only the path is kept, never the file."""

import os
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from xaydungso.domain.records import ValidationError


class MapStatus(Enum):
    AVAILABLE = "Sẵn sàng"
    MISSING = "Không tìm thấy file"
    DENIED = "Không có quyền truy cập"


@dataclass(frozen=True)
class Map:
    id: int
    name: str
    path: str
    is_default: bool
    created_at: str
    updated_at: str

    def matches(self, text: str) -> bool:
        # Python folding: SQLite LIKE ignores case for ASCII letters only.
        needle = text.strip().casefold()
        return needle in self.name.casefold() or needle in self.path.casefold()


def clean_name(name: str) -> str:
    name = name.strip()
    if not name:
        raise ValidationError("Tên bản đồ không được để trống.")
    return name


def clean_path(path: str) -> str:
    """Absolute Windows path as shown to the user (original letter case)."""
    path = path.strip().strip('"').strip()  # Explorer's "Copy as path" adds quotes.
    # Path, not os.path.isabs(): on Python 3.12 that accepts a missing drive.
    if not Path(path).is_absolute() or "\0" in path:
        raise ValidationError("Chọn file bản đồ .dwg có đường dẫn đầy đủ.")
    path = os.path.abspath(path)
    if os.path.splitext(path)[1].lower() != ".dwg":
        raise ValidationError("Bản đồ phải là file có phần mở rộng .dwg.")
    return path


def path_key(path: str) -> str:
    """Two paths with the same key are the same file to Windows.

    SQLite's NOCASE folds only ASCII; normcase also folds Vietnamese letters.
    """
    return os.path.normcase(os.path.abspath(path))
