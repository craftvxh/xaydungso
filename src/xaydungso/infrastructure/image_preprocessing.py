"""Read coordinate-table images and prepare variants for OCR (no Qt, no OCR).

Never modifies the source file or the input array. No erosion, opening or median
filter is applied to the output: those remove decimal points.
"""

import math
import os
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

# Refuse decompression bombs before they are allocated; read when cv2 loads.
os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", "80000000")

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from xaydungso.domain.records import ValidationError  # noqa: E402

EXTENSIONS = (".png", ".jpg", ".jpeg", ".bmp")
MAX_BYTES = 80 * 1024 * 1024
UNREADABLE = "Ảnh bị hỏng hoặc chưa đầy đủ. Hãy chọn ảnh khác."


class Profile(Enum):
    ORIGINAL = "original"
    GRAYSCALE = "grayscale"
    ENHANCED = "enhanced"
    BINARY = "binary"


@dataclass(frozen=True)
class PreprocessSettings:
    max_skew: float = 12.0  # A larger tilt is left for the user to fix.
    min_skew: float = 0.2  # Smaller tilts are left alone.
    skew_gain: float = 1.05  # Required improvement before rotating.
    text_height: int = 32  # Upscale small text towards this height (pixels).
    max_scale: float = 4.0
    max_side: int = 6000  # Never upscale beyond this.
    small_text: int = 9  # Warn below this height in the source image.
    clahe_clip: float = 2.0
    clahe_grid: int = 8
    noise_level: float = 1.5  # Denoise only above this estimated sigma.
    heavy_noise: float = 12.0  # Warn: false dots cannot be ruled out.
    denoise_strength: float = 1.4  # Times the noise sigma.
    threshold_offset: int = 10
    perspective: bool = True
    perspective_slope: float = 0.015  # Opposite sides diverging more than this.
    table_min_area: float = 0.02  # Of the whole image.


@dataclass(frozen=True)
class TableRegion:
    x: int
    y: int
    width: int
    height: int
    ruled: bool  # False: found from text alignment only.


@dataclass(frozen=True)
class PreparedImage:
    """Geometry-corrected image; `matrix` maps source pixels to this image."""

    image: np.ndarray
    matrix: np.ndarray
    skew: float
    scale: float
    text_height: float  # In the prepared image; 0 when unknown.
    tables: list[TableRegion] = field(default_factory=list)  # Largest first.
    warnings: list[str] = field(default_factory=list)

    def from_source(self, points) -> np.ndarray:
        return _transform(points, self.matrix)

    def to_source(self, points) -> np.ndarray:
        """Map prepared-image points back to the untouched source image."""
        return _transform(points, np.linalg.inv(self.matrix))


@dataclass(frozen=True)
class Variant:
    """`original` is the untouched source; the others share prepared geometry."""

    profile: Profile
    image: np.ndarray
    matrix: np.ndarray

    def to_source(self, points) -> np.ndarray:
        return _transform(points, np.linalg.inv(self.matrix))


def _transform(points, matrix):
    points = np.asarray(points, np.float64).reshape(-1, 1, 2)
    return cv2.perspectiveTransform(points, matrix).reshape(-1, 2)


# Reading --------------------------------------------------------------------------


def load_image(path: str | os.PathLike) -> np.ndarray:
    """Read a PNG/JPG/JPEG/BMP file as BGR; the file is only ever read."""
    path = Path(path)
    if path.suffix.lower() not in EXTENSIONS:
        raise ValidationError("Chọn ảnh PNG, JPG, JPEG hoặc BMP.")
    try:
        if path.stat().st_size > MAX_BYTES:
            raise ValidationError("Ảnh quá lớn (tối đa 80 MB).")
        # Bytes, not cv2.imread(): it cannot open Vietnamese paths on Windows.
        data = path.read_bytes()
    except FileNotFoundError:
        raise ValidationError("Không tìm thấy file ảnh.") from None
    except OSError:
        raise ValidationError("Không đọc được file ảnh.") from None
    return decode_image(data)


def decode_image(data: bytes) -> np.ndarray:
    """Decode image bytes (file or clipboard) to upright BGR."""
    if not _complete(data):
        raise ValidationError(UNREADABLE)
    buffer = np.frombuffer(data, np.uint8)
    try:
        image = cv2.imdecode(buffer, cv2.IMREAD_UNCHANGED)
        if image is not None and image.ndim == 3 and image.shape[2] == 4:
            image = _on_white(image)
        else:
            # IMREAD_COLOR also applies the EXIF orientation of phone photos.
            image = cv2.imdecode(buffer, cv2.IMREAD_COLOR)
    except cv2.error:
        raise ValidationError(UNREADABLE) from None
    if image is None:
        raise ValidationError(UNREADABLE)
    if min(image.shape[:2]) < 16:
        raise ValidationError("Ảnh quá nhỏ để đọc bảng tọa độ.")
    return image


def _complete(data: bytes) -> bool:
    """OpenCV pads truncated files with blank pixels, which would lose digits."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return b"IEND" in data[-4096:]
    if data.startswith(b"\xff\xd8\xff"):
        # Last scan must be closed (a thumbnail's end marker comes before it).
        scan = data.rfind(b"\xff\xda")
        return 0 < scan < data.rfind(b"\xff\xd9")
    if data.startswith(b"BM"):
        if len(data) < 54:
            return False
        offset = int.from_bytes(data[10:14], "little")
        width = abs(int.from_bytes(data[18:22], "little", signed=True))
        height = abs(int.from_bytes(data[22:26], "little", signed=True))
        bits = int.from_bytes(data[28:30], "little")
        compression = int.from_bytes(data[30:34], "little")
        if compression in (1, 2):  # RLE: size stored in the header.
            return len(data) >= offset + int.from_bytes(data[34:38], "little")
        return len(data) >= offset + (width * bits + 31) // 32 * 4 * height
    return False


def _on_white(image):
    # Transparent screenshots would otherwise decode as black text on black.
    if image.dtype != np.uint8:
        image = cv2.convertScaleAbs(image, alpha=255 / np.iinfo(image.dtype).max)
    if not image[:, :, 3].any():
        # Some clipboard bitmaps carry an unused, all-zero alpha channel.
        return image[:, :, :3].copy()
    alpha = image[:, :, 3:].astype(np.float32) / 255
    blended = image[:, :, :3] * alpha + 255 * (1 - alpha)
    return np.rint(blended).astype(np.uint8)


def rotate_quarter(image: np.ndarray, turns: int) -> np.ndarray:
    """Rotate clockwise by 90° steps (photos without EXIF orientation)."""
    return np.ascontiguousarray(np.rot90(image, -turns))


# Preprocessing --------------------------------------------------------------------


class ImagePreprocessor:
    def __init__(self, settings: PreprocessSettings | None = None):
        self.settings = settings or PreprocessSettings()

    def preprocess(self, image: np.ndarray) -> PreparedImage:
        """Straighten (perspective, skew) and upscale small text, in one warp."""
        settings = self.settings
        gray = self._measurable(_gray(image))
        matrix = np.eye(3)
        size = (gray.shape[1], gray.shape[0])
        skew = 0.0
        quad = self._table_quad(gray) if settings.perspective else None
        if quad is not None:
            matrix, size = _perspective(quad, size)
            work = _warp(gray, matrix, size)
        else:
            work = gray
        skew = self._skew(work)
        if skew:
            rotation, size = _rotation(skew, size)
            matrix = rotation @ matrix
            work = _warp(gray, matrix, size)
        height = _text_height(work)
        scale = self._scale(height, size)
        if scale != 1:
            # Pixel centres: without the half-pixel shift boxes drift by scale/2.
            shift = (scale - 1) / 2
            matrix = np.array([[scale, 0, shift], [0, scale, shift], [0, 0, 1]]) @ (
                matrix
            )
            size = (round(size[0] * scale), round(size[1] * scale))
        identity = np.array_equal(matrix, np.eye(3))
        prepared = image.copy() if identity else _warp(image, matrix, size)
        warnings = []
        if 0 < height < settings.small_text:
            warnings.append(
                "Chữ trong ảnh quá nhỏ, dễ nhận sai chữ số. Nên dùng ảnh rõ hơn."
            )
        if _noise(_gray(image)) > settings.heavy_noise:
            warnings.append(
                "Ảnh nhiễu nhiều, có thể xuất hiện dấu chấm giả. Hãy đối chiếu kỹ."
            )
        if not height:
            warnings.append("Không thấy chữ rõ ràng trong ảnh.")
        return PreparedImage(
            prepared,
            matrix,
            skew,
            scale,
            height * scale,
            self.find_tables(prepared),
            warnings,
        )

    def create_variants(
        self, image: np.ndarray, prepared: PreparedImage | None = None
    ) -> dict[Profile, Variant]:
        """The four profiles, for OCR to compare; `image` itself is not changed."""
        prepared = prepared or self.preprocess(image)
        gray = _gray(prepared.image)
        matrix = prepared.matrix
        # Denoise the source, not the warped image: upscaling turns noise into
        # blobs that look like decimal points and can no longer be told apart.
        clean = self._denoise(_gray(image))
        size = (gray.shape[1], gray.shape[0])
        if clean is not None:
            clean = _warp(clean, matrix, size)
        else:
            clean = gray
        enhanced = self._enhance(clean)
        return {
            Profile.ORIGINAL: Variant(Profile.ORIGINAL, image.copy(), np.eye(3)),
            Profile.GRAYSCALE: Variant(Profile.GRAYSCALE, gray, matrix),
            Profile.ENHANCED: Variant(Profile.ENHANCED, enhanced, matrix),
            Profile.BINARY: Variant(
                Profile.BINARY, self._binary(clean, prepared.text_height), matrix
            ),
        }

    def find_tables(self, image: np.ndarray) -> list[TableRegion]:
        """Candidate table regions, ruled ones first, largest first.

        Candidates only: which one holds coordinates is decided from its text.
        """
        gray = self._measurable(_gray(image))
        minimum = self.settings.table_min_area * gray.size
        mask = cv2.morphologyEx(
            _line_mask(gray), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)
        )
        found = []
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if w * h < minimum or not _is_grid(mask[y : y + h, x : x + w]):
                continue
            found.append(TableRegion(x, y, w, h, True))
        if not found:
            found = self._text_blocks(gray, minimum)
        return sorted(found, key=lambda t: t.width * t.height, reverse=True)

    def _measurable(self, gray):
        """Smoothed copy for measuring noisy images; never part of the output."""
        noisy = _noise(gray) > self.settings.noise_level
        return cv2.GaussianBlur(gray, (0, 0), 1.2) if noisy else gray

    # Geometry

    def _skew(self, gray) -> float:
        """Clockwise tilt in degrees, from row-projection sharpness."""
        settings = self.settings
        factor = min(1.0, 900 / max(gray.shape))
        small = cv2.resize(
            gray, None, fx=factor, fy=factor, interpolation=cv2.INTER_AREA
        )
        ink = _ink(small)
        # A warp's replicated border or a photo's dark edge must not vote.
        edge = max(2, min(ink.shape) // 100)
        ink[:edge] = ink[-edge:] = 0
        ink[:, :edge] = ink[:, -edge:] = 0
        points = cv2.findNonZero(ink)
        if points is None:
            return 0.0
        points = points.reshape(-1, 2).astype(np.float64)
        points -= points.mean(axis=0)

        def score(angle):
            radians = math.radians(angle)
            rows = points[:, 1] * math.cos(radians) - points[:, 0] * math.sin(radians)
            counts = np.bincount((rows - rows.min()).astype(int)).astype(np.float64)
            return float((np.diff(counts) ** 2).sum())

        best = 0.0
        # Search far beyond the limit: stopping at it would pick a false peak and
        # rotate a strongly tilted image by a wrong angle.
        for step, reach in ((1.0, 44.0), (0.25, 1.0), (0.05, 0.25)):
            angles = np.arange(best - reach, best + reach + step / 2, step)
            best = float(max(angles, key=score))
        if abs(best) < settings.min_skew or abs(best) > settings.max_skew:
            return 0.0
        if score(best) < score(0.0) * settings.skew_gain:
            return 0.0
        return best

    def _scale(self, height, size) -> float:
        if not height or height >= self.settings.text_height * 0.75:
            return 1.0
        scale = min(
            self.settings.text_height / height,
            self.settings.max_scale,
            self.settings.max_side / max(size),
        )
        return max(1.0, round(scale, 2))

    def _table_quad(self, gray):
        """Corners of a ruled table photographed at an angle, else None."""
        contours, _ = cv2.findContours(
            cv2.dilate(_line_mask(gray), np.ones((5, 5), np.uint8)),
            cv2.RETR_EXTERNAL,
            cv2.CHAIN_APPROX_SIMPLE,
        )
        if not contours:
            return None
        hull = cv2.convexHull(max(contours, key=cv2.contourArea))
        area = cv2.contourArea(hull)
        quad = cv2.approxPolyDP(hull, 0.02 * cv2.arcLength(hull, True), True)
        if len(quad) != 4 or area < 0.1 * gray.size:
            return None
        if cv2.contourArea(quad) < 0.95 * area:
            return None
        quad = _ordered(quad.reshape(4, 2).astype(np.float64))
        top, right, bottom, left = (
            quad[1] - quad[0],
            quad[2] - quad[1],
            quad[2] - quad[3],
            quad[3] - quad[0],
        )

        def between(a, b):
            return abs(a[0] * b[1] - a[1] * b[0]) / (np.hypot(*a) * np.hypot(*b))

        slope = max(between(top, bottom), between(left, right))
        # Parallel sides: plain rotation, which deskew handles more gently.
        # Strong convergence: more likely a wrong outline than a photographed table.
        return quad if self.settings.perspective_slope < slope < 0.35 else None

    # Photometry

    def _denoise(self, gray):
        noise = _noise(gray)
        if noise <= self.settings.noise_level:
            return None
        # Non-local means keeps small isolated marks that a median removes.
        strength = self.settings.denoise_strength * noise
        return cv2.fastNlMeansDenoising(gray, None, strength, 3, 21)

    def _enhance(self, gray):
        grid = (self.settings.clahe_grid, self.settings.clahe_grid)
        return cv2.createCLAHE(self.settings.clahe_clip, grid).apply(gray)

    def _binary(self, gray, height):
        block = max(15, int(height or 32) * 2) | 1
        return _threshold(gray, block, self.settings.threshold_offset)

    # Tables without ruling

    def _text_blocks(self, gray, minimum):
        boxes = _characters(gray)
        if not len(boxes):
            return []
        height = float(np.median(boxes[:, 3]))
        # Character-sized marks only, so that specks cannot bridge blocks; grown
        # enough to join neighbouring columns and rows of one table.
        marks = np.zeros(gray.shape, np.uint8)
        for x, y, w, h in boxes:
            marks[y : y + h, x : x + w] = 255
        size = (max(3, int(height * 9)), max(3, int(height * 3)))
        joined = cv2.dilate(marks, np.ones(size[::-1], np.uint8))
        _, groups = cv2.connectedComponents(joined)
        owners = groups[boxes[:, 1], boxes[:, 0]]
        found = []
        for owner in np.unique(owners):
            own = boxes[owners == owner]
            x, y = own[:, 0].min(), own[:, 1].min()
            w = (own[:, 0] + own[:, 2]).max() - x
            h = (own[:, 1] + own[:, 3]).max() - y
            if w * h >= minimum and h >= height * 3:
                # One character of margin, kept inside the image.
                left, top = max(0, x - height), max(0, y - height)
                right = min(gray.shape[1], x + w + height)
                bottom = min(gray.shape[0], y + h + height)
                box = (left, top, right - left, bottom - top)
                found.append(TableRegion(*(int(v) for v in box), False))
        return found


def _gray(image):
    return image.copy() if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)


def _threshold(gray, block, offset):
    return cv2.adaptiveThreshold(
        gray,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        block,
        offset,
    )


def _ink(gray):
    """Dark marks as 255, tolerant of uneven light (measurement only)."""
    block = max(15, min(gray.shape) // 20) | 1
    return 255 - _threshold(gray, min(block, 75), 12)


def _line_mask(gray):
    ink = _ink(gray)
    h, w = gray.shape
    # Dilate first so that slightly tilted lines still contain a straight run.
    thick = cv2.dilate(ink, np.ones((3, 3), np.uint8))
    horizontal = cv2.morphologyEx(
        thick, cv2.MORPH_OPEN, np.ones((1, max(25, w // 25)), np.uint8)
    )
    vertical = cv2.morphologyEx(
        thick, cv2.MORPH_OPEN, np.ones((max(25, h // 25), 1), np.uint8)
    )
    return horizontal | vertical


def _is_grid(mask):
    """At least two rules each way spanning most of the region."""

    def rules(fractions):
        strong = np.concatenate(([0], (fractions > 0.5).astype(np.int8), [0]))
        return int((np.diff(strong) == 1).sum())

    ink = mask > 0
    return rules(ink.mean(axis=1)) >= 2 and rules(ink.mean(axis=0)) >= 2


def _characters(gray):
    """Boxes (x, y, w, h) of marks shaped like characters; empty if too few."""
    _, _, stats, _ = cv2.connectedComponentsWithStats(_ink(gray), connectivity=8)
    stats = stats[1:]
    w, h = stats[:, cv2.CC_STAT_WIDTH], stats[:, cv2.CC_STAT_HEIGHT]
    fill = stats[:, cv2.CC_STAT_AREA] / (w * h)
    likely = (h >= 5) & (h <= gray.shape[0] / 3) & (h > w * 0.9) & (h < w * 7)
    boxes = stats[likely & (fill > 0.15), :4]
    return boxes if len(boxes) >= 8 else boxes[:0]


def _text_height(gray):
    """Median character height in pixels; 0 when there is too little text."""
    boxes = _characters(gray)
    return float(np.median(boxes[:, 3])) if len(boxes) else 0.0


def _noise(gray):
    """Noise sigma from the median Laplacian response (Immerkær, robust)."""
    kernel = np.array([[1, -2, 1], [-2, 4, -2], [1, -2, 1]], np.float32)
    response = cv2.filter2D(gray.astype(np.float32), -1, kernel)
    return float(np.median(np.abs(response))) / 0.6745 / 6


def _ordered(quad):
    """Corners as top-left, top-right, bottom-right, bottom-left."""
    total, difference = quad.sum(axis=1), quad[:, 0] - quad[:, 1]
    return quad[
        [total.argmin(), difference.argmax(), total.argmax(), difference.argmin()]
    ]


def _rotation(angle, size):
    """Rotate by -angle about the centre on a canvas that keeps every pixel."""
    w, h = size
    radians = math.radians(angle)
    cos, sin = math.cos(radians), math.sin(radians)
    new_w = math.ceil(w * abs(cos) + h * abs(sin))
    new_h = math.ceil(w * abs(sin) + h * abs(cos))
    # Image y points down: this turns a clockwise tilt back to level.
    rotate = np.array([[cos, sin, 0], [-sin, cos, 0], [0, 0, 1]])
    to_origin = np.array([[1, 0, -(w - 1) / 2], [0, 1, -(h - 1) / 2], [0, 0, 1]])
    back = np.array([[1, 0, (new_w - 1) / 2], [0, 1, (new_h - 1) / 2], [0, 0, 1]])
    return back @ rotate @ to_origin, (new_w, new_h)


def _perspective(quad, size):
    """Square up `quad`, keeping the whole image (text outside the table too)."""
    tl, tr, br, bl = quad
    width = max(np.hypot(*(tr - tl)), np.hypot(*(br - bl)))
    height = max(np.hypot(*(bl - tl)), np.hypot(*(br - tr)))
    target = np.array([[0, 0], [width, 0], [width, height], [0, height]], np.float32)
    matrix = cv2.getPerspectiveTransform(quad.astype(np.float32), target)
    w, h = size
    corners = _transform([[0, 0], [w, 0], [w, h], [0, h]], matrix)
    low = np.maximum(corners.min(axis=0), [-width, -height])
    high = np.minimum(corners.max(axis=0), [2 * width, 2 * height])
    move = np.array([[1, 0, -low[0]], [0, 1, -low[1]], [0, 0, 1]])
    return move @ matrix, (math.ceil(high[0] - low[0]), math.ceil(high[1] - low[1]))


def _warp(image, matrix, size):
    def warp(source, border):
        return cv2.warpPerspective(
            source, matrix, size, flags=cv2.INTER_CUBIC, borderMode=border
        )

    # Surroundings continue the paper's shade. Extending the sharp image would draw
    # streaks, and a flat colour would draw a frame that looks like a table.
    result = warp(cv2.GaussianBlur(image, (0, 0), 8), cv2.BORDER_REPLICATE)
    inside = cv2.warpPerspective(
        np.full(image.shape[:2], 255, np.uint8), matrix, size, flags=cv2.INTER_NEAREST
    )
    cv2.copyTo(warp(image, cv2.BORDER_REPLICATE), inside, result)
    return result
