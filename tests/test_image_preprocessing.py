"""Image reading and preprocessing, on tables drawn here (no OCR involved)."""

import hashlib
import math
import subprocess
import sys

import cv2
import numpy as np
import pytest
from test_foundation import run_python

from xaydungso.domain.records import ValidationError
from xaydungso.infrastructure.image_preprocessing import (
    ImagePreprocessor,
    PreprocessSettings,
    Profile,
    decode_image,
    load_image,
    rotate_quarter,
)

ROWS = [
    ("1", "2314219.82", "407194.90"),
    ("2", "2314202.93", "407196.10"),
    ("3", "2314202.41", "407191.63"),
    ("4", "2314219.48", "407190.28"),
]
COLUMNS = (40, 100, 290, 460)
TOP, ROW = 80, 44
BOTTOM = TOP + ROW * (len(ROWS) + 1)
FONT, SIZE = cv2.FONT_HERSHEY_SIMPLEX, 0.6


def table(ruled=True):
    """A white page with a table, and the centre of every decimal point."""
    image = np.full((BOTTOM + 120, 520, 3), 255, np.uint8)
    dots = []
    for r, cells in enumerate([("TT", "X (m)", "Y (m)"), *ROWS]):
        y = TOP + r * ROW + 30
        for x, text in zip(COLUMNS, cells, strict=False):
            x += 10
            # The point is drawn apart, at a known place: 2x2 pixels.
            for part in text.partition("."):
                if part == ".":
                    image[y - 1 : y + 1, x + 2 : x + 4] = 0
                    dots.append((x + 2.5, y - 0.5))
                    x += 7
                else:
                    cv2.putText(image, part, (x, y), FONT, SIZE, (0, 0, 0), 1, 16)
                    x += cv2.getTextSize(part, FONT, SIZE, 1)[0][0]
    if ruled:
        for r in range(len(ROWS) + 2):
            y = TOP + r * ROW
            cv2.line(image, (COLUMNS[0], y), (COLUMNS[-1], y), (0, 0, 0), 1)
        for x in COLUMNS:
            cv2.line(image, (x, TOP), (x, BOTTOM), (0, 0, 0), 1)
    return image, np.array(dots)


def apply(points, matrix):
    points = np.asarray(points, np.float64).reshape(-1, 1, 2)
    return cv2.perspectiveTransform(points, matrix).reshape(-1, 2)


def tilt(image, degrees):
    """Tilt clockwise on a larger white page; also returns the matrix used."""
    h, w = image.shape[:2]
    matrix = np.vstack(
        [cv2.getRotationMatrix2D((w / 2, h / 2), -degrees, 1), [0, 0, 1]]
    )
    matrix = np.array([[1, 0, 50], [0, 1, 50], [0, 0, 1]]) @ matrix
    size = (w + 100, h + 100)
    white = (255, 255, 255)
    return cv2.warpPerspective(image, matrix, size, borderValue=white), matrix


def noisy(image, sigma):
    noise = np.random.default_rng(7).normal(0, sigma, image.shape)
    return np.clip(image + noise, 0, 255).astype(np.uint8)


def dim(image):
    light = np.linspace(0.3, 0.75, image.shape[1])[None, :, None]
    return (image * light).astype(np.uint8)


def faint(image):
    return (215 - (255 - image.astype(int)) * 0.3).astype(np.uint8)


def missing_dots(variant, dots):
    """Decimal points with no mark clearly darker than the paper around them."""
    image = variant.image
    missing = 0
    for x, y in np.rint(apply(dots, variant.matrix)).astype(int):
        dot = image[y - 2 : y + 3, x - 2 : x + 3]
        paper = np.percentile(image[y - 12 : y + 13, x - 12 : x + 13], 80)
        missing += paper - dot.min() < 0.15 * paper
    return missing


def encode(image, extension):
    return cv2.imencode(extension, image)[1].tobytes()


# Reading


@pytest.mark.parametrize("extension", [".png", ".jpg", ".jpeg", ".bmp", ".PNG"])
def test_load_formats_from_vietnamese_path(tmp_path, extension):
    path = tmp_path / f"Ảnh tọa độ{extension}"
    image, _ = table()
    path.write_bytes(encode(image, extension.lower()))
    before = hashlib.sha256(path.read_bytes()).digest()
    loaded = load_image(path)
    assert loaded.shape == image.shape
    assert np.abs(loaded.astype(int) - image).max() <= (120 if "j" in extension else 0)
    ImagePreprocessor().create_variants(loaded)
    assert hashlib.sha256(path.read_bytes()).digest() == before


@pytest.mark.parametrize(
    "name, data, message",
    [
        ("a.gif", b"GIF89a", "PNG"),
        ("a.png", b"", "hỏng"),
        ("a.png", b"not an image", "hỏng"),
        ("a.bmp", b"BM", "hỏng"),
        ("a.jpg", b"\xff\xd8\xff\xe0", "hỏng"),
    ],
)
def test_invalid_images(tmp_path, name, data, message):
    (tmp_path / name).write_bytes(data)
    with pytest.raises(ValidationError, match=message):
        load_image(tmp_path / name)


def test_missing_and_tiny(tmp_path):
    with pytest.raises(ValidationError, match="Không tìm thấy"):
        load_image(tmp_path / "x.png")
    with pytest.raises(ValidationError, match="quá nhỏ"):
        decode_image(encode(np.zeros((8, 8, 3), np.uint8), ".png"))


@pytest.mark.parametrize("extension", [".png", ".jpg", ".bmp"])
@pytest.mark.parametrize("kept", [0.3, 0.7, 0.98])
def test_truncated_files_are_refused(extension, kept):
    # OpenCV would fill the missing rows with blank paper: lost points.
    data = encode(noisy(table()[0], 20), extension)
    with pytest.raises(ValidationError, match="hỏng"):
        decode_image(data[: int(len(data) * kept)])


def test_transparent_background_becomes_white():
    image, _ = table()
    alpha = 255 - cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    black = np.zeros_like(image)
    decoded = decode_image(encode(np.dstack([black, alpha]), ".png"))
    assert np.abs(decoded.astype(int) - image).max() <= 1


def test_unused_alpha_channel_is_ignored():
    image, _ = table()
    zero = np.zeros(image.shape[:2], np.uint8)
    decoded = decode_image(encode(np.dstack([image, zero]), ".png"))
    assert np.array_equal(decoded, image)


def test_exif_orientation_is_applied():
    image, _ = table()
    sideways = rotate_quarter(image, -1)
    data = encode(sideways, ".jpg")
    # Orientation 6: the viewer must turn the stored picture clockwise.
    tiff = b"MM\x00\x2a\x00\x00\x00\x08\x00\x01\x01\x12\x00\x03\x00\x00\x00\x01"
    exif = b"Exif\x00\x00" + tiff + b"\x00\x06\x00\x00\x00\x00\x00\x00"
    segment = b"\xff\xe1" + (len(exif) + 2).to_bytes(2, "big") + exif
    decoded = decode_image(data[:2] + segment + data[2:])
    assert decoded.shape == image.shape
    assert np.abs(decoded.astype(int) - image).mean() < 5


def test_rotate_quarter():
    image, _ = table()
    assert rotate_quarter(image, 1).shape[:2] == image.shape[1::-1]
    assert np.array_equal(rotate_quarter(rotate_quarter(image, 1), 3), image)
    assert np.array_equal(rotate_quarter(image, 2), image[::-1, ::-1])


# Preprocessing


def test_source_is_never_modified():
    image, _ = table()
    before = image.copy()
    image.setflags(write=False)
    variants = ImagePreprocessor().create_variants(image)
    assert np.array_equal(image, before)
    original = variants[Profile.ORIGINAL]
    assert np.array_equal(original.image, before)
    assert not np.shares_memory(original.image, image)
    assert list(variants) == list(Profile)
    assert set(np.unique(variants[Profile.BINARY].image)) == {0, 255}
    shapes = {v.image.shape for p, v in variants.items() if p is not Profile.ORIGINAL}
    assert len(shapes) == 1


@pytest.mark.parametrize("ruled", [True, False])
@pytest.mark.parametrize("degrees", [-10, -3, -0.6, 0, 0.6, 3, 10])
def test_deskew(degrees, ruled):
    image, matrix = tilt(table(ruled)[0], degrees)
    prepared = ImagePreprocessor().preprocess(image)
    assert prepared.skew == pytest.approx(degrees, abs=0.3)
    row = apply([(COLUMNS[0], TOP), (COLUMNS[-1], TOP)], prepared.matrix @ matrix)
    slope = math.degrees(math.atan2(*(row[1] - row[0])[::-1]))
    assert abs(slope) < 0.3


@pytest.mark.parametrize("degrees", [-30, -15, 15, 30])
def test_tilt_beyond_the_limit_is_left_alone(degrees):
    assert ImagePreprocessor().preprocess(tilt(table()[0], degrees)[0]).skew == 0


def test_level_image_is_not_rotated():
    assert ImagePreprocessor().preprocess(table()[0]).skew == 0


def test_perspective_is_squared_up():
    image, _ = table()
    h, w = image.shape[:2]
    corners = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    seen = np.float32([[70, 30], [w + 10, 60], [w + 60, h + 30], [20, h + 10]])
    matrix = cv2.getPerspectiveTransform(corners, seen)
    white = (255, 255, 255)
    photo = cv2.warpPerspective(image, matrix, (w + 90, h + 80), borderValue=white)
    prepared = ImagePreprocessor().preprocess(photo)
    tl, tr, br, bl = apply(
        [
            (COLUMNS[0], TOP),
            (COLUMNS[-1], TOP),
            (COLUMNS[-1], BOTTOM),
            (COLUMNS[0], BOTTOM),
        ],
        prepared.matrix @ matrix,
    )
    for a, b in ((tl, tr), (bl, br)):
        assert abs(b[1] - a[1]) < 0.012 * abs(b[0] - a[0])
    for a, b in ((tl, bl), (tr, br)):
        assert abs(b[0] - a[0]) < 0.012 * abs(b[1] - a[1])


CASES = {
    "clean": lambda i: i,
    "dim": dim,
    "faint": faint,
    "noisy": lambda i: noisy(i, 12),
    "dim and noisy": lambda i: noisy(dim(i), 5),
    "jpeg": lambda i: decode_image(
        cv2.imencode(".jpg", i, [cv2.IMWRITE_JPEG_QUALITY, 50])[1].tobytes()
    ),
}


@pytest.mark.parametrize("ruled", [True, False])
@pytest.mark.parametrize("degrees", [0, 2.5])
@pytest.mark.parametrize("case", CASES)
def test_decimal_points_survive_in_every_profile(case, degrees, ruled):
    image, dots = table(ruled)
    if degrees:
        image, matrix = tilt(image, degrees)
        dots = apply(dots, matrix)
    variants = ImagePreprocessor().create_variants(CASES[case](image))
    lost = {p.value: missing_dots(v, dots) for p, v in variants.items()}
    assert lost == dict.fromkeys(lost, 0)


def test_dot_check_detects_a_missing_dot():
    image, dots = table()
    for x, y in dots.astype(int):
        image[y - 1 : y + 2, x - 1 : x + 3] = 255
    variants = ImagePreprocessor().create_variants(image)
    assert missing_dots(variants[Profile.GRAYSCALE], dots) == len(dots)


@pytest.mark.parametrize("sigma", [6, 12, 20])
def test_noise_creates_no_false_dots(sigma):
    image, _ = table()
    preprocessor = ImagePreprocessor()
    prepared = preprocessor.preprocess(noisy(image, sigma))
    binary = preprocessor.create_variants(noisy(image, sigma), prepared)[Profile.BINARY]
    (x0, y0), (x1, y1) = apply([(50, BOTTOM + 15), (450, BOTTOM + 100)], binary.matrix)
    assert (binary.image[int(y0) : int(y1), int(x0) : int(x1)] == 255).all()


@pytest.mark.parametrize("case", CASES)
@pytest.mark.parametrize("degrees", [0, 4])
def test_ruled_table_is_found(case, degrees):
    image, matrix = tilt(table()[0], degrees)
    prepared = ImagePreprocessor().preprocess(CASES[case](image))
    found = prepared.tables[0]
    assert found.ruled
    corners = apply(
        [(COLUMNS[0], TOP), (COLUMNS[-1], BOTTOM)], prepared.matrix @ matrix
    )
    margin = 8 * prepared.scale
    assert (found.x, found.y) == pytest.approx(tuple(corners[0]), abs=margin)
    end = (found.x + found.width, found.y + found.height)
    assert end == pytest.approx(tuple(corners[1]), abs=margin)


@pytest.mark.parametrize("case", ["clean", "dim", "faint", "noisy"])
def test_table_without_rules_covers_all_text(case):
    image, dots = table(ruled=False)
    prepared = ImagePreprocessor().preprocess(CASES[case](image))
    found = prepared.tables[0]
    assert not found.ruled
    text = [(COLUMNS[0] + 10, TOP + 20), (COLUMNS[2] + 110, BOTTOM - 14)]
    for x, y in apply([*dots, *text], prepared.matrix):
        assert found.x <= x <= found.x + found.width
        assert found.y <= y <= found.y + found.height


def test_blank_page_warns_and_has_no_table():
    prepared = ImagePreprocessor().preprocess(np.full((300, 400, 3), 255, np.uint8))
    assert prepared.tables == [] and "Không thấy chữ" in prepared.warnings[0]


def test_heavy_noise_is_warned():
    preprocessor = ImagePreprocessor()
    assert "nhiễu" in preprocessor.preprocess(noisy(table()[0], 40)).warnings[0]
    assert preprocessor.preprocess(noisy(table()[0], 12)).warnings == []


def test_small_text_is_enlarged_and_warned():
    image, _ = table()
    small = cv2.resize(image, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    prepared = ImagePreprocessor().preprocess(small)
    assert prepared.scale > 2
    assert "quá nhỏ" in prepared.warnings[0]
    assert prepared.image.shape[0] == round(small.shape[0] * prepared.scale)


def test_boxes_map_back_to_the_source():
    image, dots = table()
    image, matrix = tilt(image, 3)
    prepared = ImagePreprocessor().preprocess(image)
    source = apply(dots, matrix)
    there = apply(source, prepared.matrix)
    assert prepared.to_source(there) == pytest.approx(source, abs=1e-6)
    for variant in ImagePreprocessor().create_variants(image, prepared).values():
        there = apply(source, variant.matrix)
        assert variant.to_source(there) == pytest.approx(source, abs=1e-6)


def test_scaling_does_not_shift_pixels():
    # The centre of a source pixel must land on the same mark after enlarging.
    image, dots = table()
    prepared = ImagePreprocessor().preprocess(image)
    assert prepared.scale > 1
    gray = cv2.cvtColor(prepared.image, cv2.COLOR_BGR2GRAY)
    x, y = apply(dots, prepared.matrix)[0]
    patch = 255.0 - gray[int(y) - 5 : int(y) + 6, int(x) - 5 : int(x) + 6]
    ys, xs = np.mgrid[int(y) - 5 : int(y) + 6, int(x) - 5 : int(x) + 6]
    assert (patch * xs).sum() / patch.sum() == pytest.approx(x, abs=0.6)
    assert (patch * ys).sum() / patch.sum() == pytest.approx(y, abs=0.6)


def test_settings_are_adjustable():
    image, _ = tilt(table()[0], 5)
    settings = PreprocessSettings(max_skew=2, max_scale=1)
    prepared = ImagePreprocessor(settings).preprocess(image)
    assert prepared.skew == 0 and prepared.scale == 1


def test_grayscale_input():
    gray = cv2.cvtColor(table()[0], cv2.COLOR_BGR2GRAY)
    variants = ImagePreprocessor().create_variants(gray)
    assert variants[Profile.ORIGINAL].image.ndim == 2


def test_application_start_does_not_load_opencv():
    code = (
        "import sys, xaydungso.worker;"
        "assert 'cv2' not in sys.modules and 'numpy' not in sys.modules;"
        # qfluentwidgets itself imports numpy when it is installed.
        "import xaydungso.app; assert 'cv2' not in sys.modules"
    )
    subprocess.run([sys.executable, "-c", code], check=True)


def test_decompression_bomb_is_refused():
    import struct
    import zlib

    def chunk(kind, body):
        check = zlib.crc32(kind + body)
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", check)

    header = struct.pack(">IIBBBBB", 60000, 60000, 8, 0, 0, 0, 0)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
    data += chunk(b"IDAT", zlib.compress(b"\0" * 1000)) + chunk(b"IEND", b"")
    with pytest.raises(ValidationError, match="hỏng"):
        decode_image(data)


# Clipboard


def test_clipboard():
    run_python("""
        import numpy as np
        from PyQt6.QtCore import QMimeData, QUrl
        from PyQt6.QtGui import QColor, QImage
        from PyQt6.QtWidgets import QApplication
        from xaydungso.domain.records import ValidationError
        from xaydungso.infrastructure.image_preprocessing import decode_image
        from xaydungso.presentation.clipboard_image import read_clipboard

        app = QApplication([])
        image = QImage(60, 40, QImage.Format.Format_RGB32)
        image.fill(QColor(10, 20, 30))
        image.setPixelColor(5, 7, QColor(200, 100, 50))
        app.clipboard().setImage(image)
        result = read_clipboard(app.clipboard().mimeData())
        assert result.path is None
        pixels = decode_image(result.data)
        assert pixels.shape == (40, 60, 3)
        assert pixels[7, 5].tolist() == [50, 100, 200]
        assert pixels[0, 0].tolist() == [30, 20, 10]

        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile('C:/x/anh.png')])
        assert read_clipboard(mime).path == 'C:/x/anh.png'

        two = QMimeData()
        two.setUrls([QUrl.fromLocalFile('C:/a.png'), QUrl.fromLocalFile('C:/b.png')])
        text = QMimeData()
        text.setText('407194.90')
        web = QMimeData()
        web.setUrls([QUrl('https://example.com/a.png')])
        for bad in (None, QMimeData(), text, two, web):
            try:
                read_clipboard(bad)
            except ValidationError:
                continue
            raise SystemExit('accepted')
    """)
