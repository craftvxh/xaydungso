"""Run on Windows: uv run python packaging/build_windows.py [--dist FOLDER]."""

import argparse
import subprocess
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dist", default="dist", help="output folder")
    options = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    subprocess.run(
        ["uv", "sync", "--locked", "--group", "packaging"], cwd=root, check=True
    )
    subprocess.run(
        [
            "uv",
            "run",
            "--locked",
            "--group",
            "packaging",
            "pyinstaller",
            "--onedir",
            "--windowed",
            "--noupx",
            "--name",
            "XayDungSo",
            "--paths",
            "src",
            "--collect-data",
            "qfluentwidgets",
            "--collect-data",
            "qframelesswindow",
            "--collect-data",
            "tzdata",
            "--hidden-import",
            "xaydungso.worker",
            # OCR: models and configuration; engine modules are imported by name.
            "--collect-data",
            "rapidocr",
            "--hidden-import",
            "rapidocr.inference_engine.onnxruntime",
            "--hidden-import",
            "win32com.client",
            "--hidden-import",
            "pythoncom",
            # Hướng dẫn viewer: PDFium DLL and its version files.
            "--collect-binaries",
            "pypdfium2_raw",
            "--collect-data",
            "pypdfium2_raw",
            "--collect-data",
            "pypdfium2",
            # Absolute sources: --specpath build makes relative ones resolve
            # against build/, not the project root.
            "--add-data",
            f"{root / 'templates/so_theo_doi.xlsx'};templates",
            "--add-data",
            f"{root / 'guides'};guides",
            "--add-data",
            f"{root / 'src/xaydungso/presentation/icons'};xaydungso/presentation/icons",
            "--add-data",
            f"{root / 'src/xaydungso/presentation/logo.svg'};xaydungso/presentation",
            "--icon",
            str(root / "packaging" / "xaydungso.ico"),
            "--specpath",
            "build",
            "--distpath",
            options.dist,
            "--workpath",
            "build/pyinstaller",
            "src/xaydungso/__main__.py",
        ],
        cwd=root,
        check=True,
    )
    # OpenCV's video reader (30 MB) is loaded only for video files.
    for codec in (root / options.dist / "XayDungSo").rglob("opencv_videoio_ffmpeg*"):
        codec.unlink()


if __name__ == "__main__":
    main()
