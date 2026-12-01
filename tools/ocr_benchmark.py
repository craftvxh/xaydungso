"""Score coordinate extraction on real images with human-checked answers.

Put each image in one folder with a text file of the same name holding the right
answer, one "Y,X" line per point (the format "Sao chép Y,X" produces):

    thua_12.png
    thua_12.txt      407194.90,2314219.82
                     407196.10,2314202.93

    uv run python tools/ocr_benchmark.py FOLDER [--profiles]

--profiles also scores each preprocessing profile on its own. Nothing is uploaded
or written; keep personal images outside the repository.
"""

import argparse
import sys
import time
from collections import Counter
from pathlib import Path

import win32api
import win32process

from xaydungso.core.paths import ocr_models
from xaydungso.domain.coordinate_parser import parse_number
from xaydungso.domain.coordinate_table import compact, merge_tables, read_table
from xaydungso.infrastructure.image_preprocessing import EXTENSIONS, load_image
from xaydungso.infrastructure.ocr import OcrEngine, TableExtractor


def distance(a: str, b: str) -> int:
    """Levenshtein edit distance, for the character error rate."""
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        previous, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            cost = min(row[j] + 1, row[j - 1] + 1, previous + (x != y))
            previous, row[j] = row[j], cost
    return row[-1]


def answers(path: Path) -> list[tuple[str, str]]:
    """(x, y) pairs from "Y,X" lines, digits exactly as printed."""
    rows = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if line.strip():
            y, x = line.split(",")
            rows.append((x.strip(), y.strip()))
    return rows


def normal(text: str) -> str:
    value = parse_number(text).value
    return compact(text) if value is None else f"{value:f}"


def score(table, expected) -> Counter:
    total = Counter(images=1, rows=len(expected), cells=2 * len(expected))
    total["image row count right"] = len(table.rows) == len(expected)
    for i, want in enumerate(expected):
        row = table.rows[i] if i < len(table.rows) else None
        right = 0
        for text, cell in zip(want, (row.x, row.y) if row else (None, None)):
            got = normal(cell.text) if cell else ""
            total["characters"] += len(text)
            total["character errors"] += distance(text, got)
            total["cells marked"] += bool(cell and cell.suspicious)
            right += got == text
            if got != text:
                total["cells wrong"] += 1
                total["cells never shown"] += cell is None
                total["WRONG AND NOT MARKED"] += bool(cell and not cell.suspicious)
        total["cells exact"] += right
        total["rows exact"] += right == 2
        if row and (normal(row.x.text), normal(row.y.text)) == want[::-1]:
            total["rows with X/Y swapped"] += 1
    total["extra rows"] = max(0, len(table.rows) - len(expected))
    return total


def show(title: str, total: Counter, times: list[float]):
    def rate(part, whole):
        return f"{total[part]}/{total[whole]} = {total[part] / total[whole]:.2%}"

    print(f"\n{title}: {total['images']} images")
    print("  Character error rate   ", rate("character errors", "characters"))
    print("  Coordinate exact match ", rate("cells exact", "cells"))
    print("  Row exact match        ", rate("rows exact", "rows"))
    print("  Rows with X/Y swapped  ", rate("rows with X/Y swapped", "rows"))
    print("  Cells needing a check  ", rate("cells marked", "cells"))
    print("  Cells never shown      ", rate("cells never shown", "cells"))
    print("  WRONG AND NOT MARKED   ", rate("WRONG AND NOT MARKED", "cells"))
    print("  Extra rows             ", total["extra rows"])
    print(
        f"  Seconds per image       {sum(times) / len(times):.1f} (max {max(times):.1f})"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--profiles", action="store_true")
    options = parser.parse_args()
    cases = [
        (path, answers(path.with_suffix(".txt")))
        for path in sorted(options.folder.iterdir())
        if path.suffix.lower() in EXTENSIONS and path.with_suffix(".txt").is_file()
    ]
    if not cases:
        print("No image with a .txt answer found.", file=sys.stderr)
        return 1
    extractor = TableExtractor(OcrEngine(ocr_models()))
    extractor.engine.read(load_image(cases[0][0]))  # Load the models first.
    totals: dict[str, tuple[Counter, list[float]]] = {}
    for path, expected in cases:
        image = load_image(path)
        start = time.perf_counter()
        table = extractor.extract(image)
        spent = time.perf_counter() - start
        found = score(table, expected)
        runs = {"Full pipeline": (found, spent)}
        if found["cells wrong"] or found["extra rows"]:
            marked = "NOT all marked" if found["WRONG AND NOT MARKED"] else "marked"
            print(f"{path.name}: {found['cells wrong']} wrong cells, {marked}")
        if options.profiles:
            prepared = extractor.preprocessor.preprocess(image)
            variants = extractor.preprocessor.create_variants(image, prepared)
            for profile, variant in variants.items():
                start = time.perf_counter()
                items = extractor._items(variant, prepared)
                single = merge_tables([read_table(items)])
                spent = time.perf_counter() - start
                runs[profile.value] = score(single, expected), spent
        for name, (result, seconds) in runs.items():
            total, times = totals.setdefault(name, (Counter(), []))
            total.update(result)
            times.append(seconds)
    for name, (total, times) in totals.items():
        show(name, total, times)
    memory = win32process.GetProcessMemoryInfo(win32api.GetCurrentProcess())
    print(f"\nPeak memory: {memory['PeakWorkingSetSize'] >> 20} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
