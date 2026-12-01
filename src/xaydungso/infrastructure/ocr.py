"""Offline recognition: PaddleOCR's PP-OCR models on ONNX Runtime (RapidOCR).

Import only where needed: loading takes about a second and ~150 MB. Models are
local files with explicit paths, so nothing is ever downloaded.
"""

import os
import threading
from dataclasses import replace
from pathlib import Path

import numpy as np

from xaydungso.domain.coordinate_table import (
    Cell,
    Table,
    TextItem,
    add_reading,
    distrust,
    merge_tables,
    read_table,
)
from xaydungso.domain.records import ValidationError
from xaydungso.infrastructure.image_preprocessing import (
    ImagePreprocessor,
    PreparedImage,
    Profile,
    Variant,
)

# Benchmark: these three agree on clean text; `binary` loses digits on blur/JPEG.
PASSES = (Profile.ORIGINAL, Profile.ENHANCED)
RECHECK = Profile.GRAYSCALE


class OcrEngine:
    """One loaded model, reused. Calls are serialized: the engine keeps state."""

    def __init__(self, models: Path):
        self.models = Path(models)
        self._engine = None
        self._lock = threading.Lock()

    def _load(self):
        if self._engine is None:
            detector = self.models / "PP-OCRv6_det_small.onnx"
            recognizer = self.models / "PP-OCRv6_rec_small.onnx"
            if not detector.is_file() or not recognizer.is_file():
                raise ValidationError(
                    "Thiếu dữ liệu nhận dạng chữ. Hãy cài lại ứng dụng."
                )
            from rapidocr import RapidOCR

            self._engine = RapidOCR(
                params={
                    "Global.use_cls": False,
                    "Global.log_level": "critical",  # Never log recognized text.
                    # Keep weak readings: they are shown as suspicious, not dropped.
                    "Global.text_score": 0.0,
                    "Global.max_side_len": 3000,
                    # More threads than fast cores slow hybrid CPUs down, and the
                    # rest of the computer should stay usable meanwhile.
                    "EngineConfig.onnxruntime.intra_op_num_threads": min(
                        4, os.cpu_count() or 1
                    ),
                    "Det.model_path": str(detector),
                    "Rec.model_path": str(recognizer),
                }
            )
        return self._engine

    def read(self, image: np.ndarray) -> list[tuple[str, float, np.ndarray]]:
        """(text, confidence, four corners) of every text line."""
        with self._lock:
            result = self._load()(image, use_det=True, use_rec=True)
        if getattr(result, "boxes", None) is None or result.txts is None:
            return []
        return [
            (text, float(score), np.asarray(box, float))
            for text, score, box in zip(
                result.txts, result.scores, result.boxes, strict=True
            )
        ]

    def read_line(self, image: np.ndarray) -> tuple[str, float]:
        """One cropped cell, without searching for text in it."""
        with self._lock:
            result = self._load()(image, use_det=False, use_rec=True)
        if not result.txts:
            return "", 0.0
        return result.txts[0], float(result.scores[0])


class TableExtractor:
    """Image -> coordinate table, comparing several passes over the image."""

    def __init__(
        self, engine: OcrEngine, preprocessor: ImagePreprocessor | None = None
    ):
        self.engine = engine
        self.preprocessor = preprocessor or ImagePreprocessor()

    def extract(self, image: np.ndarray) -> Table:
        prepared = self.preprocessor.preprocess(image)
        variants = self.preprocessor.create_variants(image, prepared)
        tables = [
            read_table(self._items(variants[profile], prepared)) for profile in PASSES
        ]
        recheck = variants[RECHECK]
        if not any(table.rows for table in tables):
            tables = [read_table(self._items(recheck, prepared))]
        merged = merge_tables(tables)
        warnings = [*prepared.warnings, *merged.warnings]
        if len([t for t in tables if t.rows]) == 1:
            warnings.append(
                "Chỉ một trong các lần đọc tìm thấy bảng. Hãy kiểm tra toàn bộ số."
            )
        rows = tuple(
            replace(row, x=self._again(row.x, recheck), y=self._again(row.y, recheck))
            for row in merged.rows
        )
        table = replace(merged, rows=rows, warnings=tuple(warnings))
        poor = (
            bool(prepared.warnings)
            or len(tables) == 1
            or not all(t.header_found for t in tables)
        )
        return distrust(table, poor)

    def _items(self, variant: Variant, prepared: PreparedImage) -> list[TextItem]:
        items = []
        for text, score, corners in self.engine.read(variant.image):
            source = variant.to_source(corners)
            if variant.profile is Profile.ORIGINAL:
                corners = prepared.from_source(corners)
            items.append(TextItem(text, score, _bounds(corners), _bounds(source)))
        return items

    def _again(self, cell: Cell, variant: Variant) -> Cell:
        """Read one cell cut out on its own. Adds doubt or agreement, never text."""
        if cell.box is None:
            return cell
        x0, y0, x1, y1 = cell.box
        margin = (y1 - y0) * 0.15
        height, width = variant.image.shape[:2]
        left, top = int(max(0, x0 - margin)), int(max(0, y0 - margin))
        right, bottom = int(min(width, x1 + margin)), int(min(height, y1 + margin))
        if right - left < 4 or bottom - top < 4:
            return cell
        text, score = self.engine.read_line(variant.image[top:bottom, left:right])
        return add_reading(cell, text, score)


def _bounds(corners) -> tuple[float, float, float, float]:
    low, high = corners.min(axis=0), corners.max(axis=0)
    return float(low[0]), float(low[1]), float(high[0]), float(high[1])
