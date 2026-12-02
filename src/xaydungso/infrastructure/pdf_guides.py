"""Read-only PDF user guides (one file per tab), rendered by PDFium."""

from dataclasses import dataclass
from pathlib import Path

POINTS_PER_INCH = 72


class GuideError(RuntimeError):
    """A guide file is missing or cannot be read; the message is for the user."""


@dataclass(frozen=True)
class RenderedPage:
    """RGB pixels, top row first, `stride` bytes per row."""

    data: bytes
    width: int
    height: int
    stride: int


class PdfGuide:
    def __init__(self, path: Path):
        import pypdfium2 as pdfium

        try:
            self._document = pdfium.PdfDocument(str(path))
        except (pdfium.PdfiumError, OSError) as error:
            raise GuideError("Không mở được file hướng dẫn.") from error
        # Page sizes in points, read once (the viewer lays out every page).
        self.sizes = []
        for index in range(len(self._document)):
            page = self._document[index]
            self.sizes.append(tuple(page.get_size()))
            page.close()
        if not self.sizes:
            self.close()
            raise GuideError("File hướng dẫn không có trang nào.")

    def __len__(self):
        return len(self.sizes)

    def render(self, index: int, pixels_per_inch: float) -> RenderedPage:
        import pypdfium2 as pdfium

        page = self._document[index]
        try:
            bitmap = page.render(
                scale=pixels_per_inch / POINTS_PER_INCH, rev_byteorder=True
            )
            return RenderedPage(
                bytes(bitmap.buffer), bitmap.width, bitmap.height, bitmap.stride
            )
        except pdfium.PdfiumError as error:
            raise GuideError("Không vẽ được trang hướng dẫn.") from error
        finally:
            page.close()

    def close(self):
        self._document.close()


class PdfGuides:
    """`<folder>/<name>.pdf`; a tab shows its Hướng dẫn button only if present."""

    def __init__(self, folder: Path):
        self.folder = Path(folder)

    def path(self, name: str) -> Path:
        return self.folder / f"{name}.pdf"

    def exists(self, name: str) -> bool:
        return self.path(name).is_file()

    def open(self, name: str) -> PdfGuide:
        return PdfGuide(self.path(name))
