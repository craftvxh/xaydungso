"""Read an image (or one copied image file) from the Windows clipboard."""

from dataclasses import dataclass

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, QMimeData
from PyQt6.QtGui import QImage

from xaydungso.domain.records import ValidationError


@dataclass(frozen=True)
class ClipboardImage:
    """Exactly one is set; decoding happens off the UI thread."""

    data: bytes | None = None
    path: str | None = None


def read_clipboard(mime: QMimeData | None) -> ClipboardImage:
    if mime is not None:
        # A file copied in Explorer: the file itself, not its icon.
        files = [url.toLocalFile() for url in mime.urls() if url.isLocalFile()]
        if len(files) > 1:
            raise ValidationError("Chỉ dán một ảnh mỗi lần.")
        if files:
            return ClipboardImage(path=files[0])
        image = QImage(mime.imageData()) if mime.hasImage() else QImage()
        if not image.isNull():
            return ClipboardImage(data=_png(image))
    raise ValidationError("Clipboard không có ảnh. Hãy sao chép ảnh rồi dán lại.")


def _png(image: QImage) -> bytes:
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buffer, "PNG"):  # Lossless.
        raise ValidationError("Không đọc được ảnh từ clipboard.")
    return bytes(data)
