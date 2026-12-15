"""Image -> coordinates -> AutoCAD. Images are opaque here (numpy arrays outside)."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from xaydungso.application.maps import MapService
from xaydungso.application.ports import CadService
from xaydungso.domain.coordinate_parser import check_rows
from xaydungso.domain.coordinate_table import Table
from xaydungso.domain.coordinates import to_cad
from xaydungso.domain.records import ValidationError


class ImageTools(Protocol):
    """Reading and recognition; implemented lazily in infrastructure."""

    def load(self, path: str) -> Any: ...
    def decode(self, data: bytes) -> Any: ...
    def rotate(self, image: Any, turns: int) -> Any: ...
    def extract(self, image: Any) -> Table: ...


@dataclass(frozen=True)
class OpenResult:
    """`drawn` is False when location warnings need the user's decision first."""

    drawn: bool
    warnings: tuple[str, ...] = ()
    writable: bool = False  # Saving the drawing in AutoCAD would keep the line.


class CoordinateExtractionService:
    def __init__(
        self, images: ImageTools, maps: MapService, cad: Callable[[], CadService]
    ):
        self.images, self.maps, self.cad = images, maps, cad

    def load_file(self, path: str) -> Any:
        return self.images.load(path)

    def load_bytes(self, data: bytes) -> Any:
        return self.images.decode(data)

    def rotate(self, image: Any, turns: int) -> Any:
        return self.images.rotate(image, turns)

    def extract(self, image: Any, area: tuple[int, int, int, int] | None = None):
        """Read the table, or only `area` (x0, y0, x1, y1) of the image."""
        if area is not None:
            x0, y0, x1, y1 = area
            image = image[y0:y1, x0:x1]
        table = self.images.extract(image)
        if not table.rows:
            hint = " ".join(table.warnings)
            raise ValidationError(
                "Không tìm thấy bảng tọa độ. Hãy kéo chuột chọn vùng bảng trên ảnh, "
                f"hoặc dùng ảnh rõ hơn. {hint}".strip()
            )
        return table

    def open_in_autocad(
        self,
        map_id: int,
        rows: Sequence[tuple[str, str]],
        *,
        accept_location: bool = False,
    ) -> OpenResult:
        """Open the chosen map and draw the confirmed (x, y) rows; never saves."""
        checked = check_rows(rows)  # Again: the last gate before AutoCAD.
        if not checked.valid:
            raise ValidationError("Tọa độ chưa hợp lệ. Hãy sửa các ô báo lỗi.")
        path = self.maps.existing_path(map_id)
        coordinates = to_cad(checked.points)
        with self.cad() as cad:
            cad.connect()
            document = cad.open_document(path)
            warnings = tuple(cad.check_location(coordinates))
            if warnings and not accept_location:
                return OpenResult(False, warnings, not document.read_only)
            cad.draw_polygon(coordinates)
            cad.zoom_to_coordinates(coordinates)
            return OpenResult(True, warnings, not document.read_only)
