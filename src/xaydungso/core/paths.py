"""Shared locations for GUI and GUI-independent reminder worker (Windows)."""

import importlib.util
import os
import sys
from pathlib import Path


def data_directory() -> Path:
    override = os.environ.get("XAYDUNGSO_DATA_DIR")
    if override:
        return Path(override).expanduser()
    return Path(os.environ["LOCALAPPDATA"]) / "xaydungso"


def template_path() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "templates/so_theo_doi.xlsx"
    return Path(__file__).resolve().parents[3] / "templates/so_theo_doi.xlsx"


def guide_directory() -> Path:
    """Per-tab user guides (PDF), shipped with the app."""
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "guides"
    return Path(__file__).resolve().parents[3] / "guides"


def ocr_models() -> Path:
    """Recognition models: shipped with the package, never downloaded."""
    # find_spec does not import rapidocr (slow, and not needed to find a folder).
    package = importlib.util.find_spec("rapidocr")
    if package is None or not package.origin:
        return Path("rapidocr/models")  # Reported as missing when used.
    return Path(package.origin).parent / "models"
