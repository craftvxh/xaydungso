"""Hướng dẫn: per-tab PDF guides opened in an in-app viewer."""

from test_foundation import run_python

# A three-page A4 PDF written by Qt (no extra test dependency).
MAKE_PDF = """
    from PyQt6.QtCore import QPointF
    from PyQt6.QtGui import QPageSize, QPainter, QPdfWriter

    def make_pdf(path, pages=3):
        writer = QPdfWriter(str(path))
        writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        painter = QPainter(writer)
        for number in range(1, pages + 1):
            if number > 1:
                writer.newPage()
            painter.drawText(QPointF(200, 400), f"Trang {number}")
        painter.end()
"""


def test_reader_lists_pages_and_renders(tmp_path):
    run_python(
        MAKE_PDF
        + f"""
    from pathlib import Path
    from PyQt6.QtGui import QGuiApplication
    from xaydungso.infrastructure.pdf_guides import GuideError, PdfGuides

    app = QGuiApplication([])
    folder = Path(r"{tmp_path}")
    make_pdf(folder / "ho_so.pdf")
    (folder / "hong.pdf").write_bytes(b"not a pdf")
    guides = PdfGuides(folder)
    assert guides.exists("ho_so") and not guides.exists("tong_quan")
    guide = guides.open("ho_so")
    assert len(guide) == 3
    width, height = guide.sizes[0]
    assert round(width) == 595 and round(height) == 842  # A4 in points.
    page = guide.render(0, 72)
    assert (page.width, page.height) == (round(width), round(height))
    assert len(page.data) >= page.stride * page.height
    guide.close()
    for name in ("hong", "khong_co"):
        try:
            guides.open(name)
        except GuideError as error:
            assert str(error) == "Không mở được file hướng dẫn."
        else:
            raise AssertionError(name)
    """
    )


def test_viewer_zooms_fits_and_follows_scroll(tmp_path):
    run_python(
        MAKE_PDF
        + f"""
    from pathlib import Path
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication
    from xaydungso.infrastructure.pdf_guides import PdfGuides
    from xaydungso.presentation.guide_viewer import GuideDialog, ZOOM_MAX, ZOOM_MIN

    app = QApplication([])
    folder = Path(r"{tmp_path}")
    make_pdf(folder / "ho_so.pdf")
    (folder / "hong.pdf").write_bytes(b"not a pdf")
    guides = PdfGuides(folder)

    dialog = GuideDialog(guides, "ho_so", "Quản lý hồ sơ")
    dialog.show()
    QTest.qWait(100)
    assert dialog.windowTitle() == "Hướng dẫn — Quản lý hồ sơ"
    assert not dialog.save_button.isVisible()
    assert len(dialog.pages) == 3
    assert dialog.page_label.text() == "Trang 1 / 3"
    room = dialog.scroll.viewport().width()
    fitted = dialog.pages[0].width()
    assert dialog.fit and room - 40 <= fitted <= room  # Vừa chiều rộng.
    assert dialog.pages[0].pixmap() is not None and not dialog.pages[0].pixmap().isNull()
    assert 0 in dialog.rendered and 2 not in dialog.rendered  # Lazy drawing.

    dialog.zoom_in_button.click()
    QTest.qWait(20)
    assert not dialog.fit and dialog.pages[0].width() > fitted
    assert dialog.zoom_label.text() == f"{{round(dialog.zoom * 100)}}%"
    for _ in range(20):
        dialog.zoom_in_button.click()
    assert dialog.zoom == ZOOM_MAX and not dialog.zoom_in_button.isEnabled()
    for _ in range(20):
        dialog.zoom_out_button.click()
    assert dialog.zoom == ZOOM_MIN and not dialog.zoom_out_button.isEnabled()
    dialog.fit_button.click()
    QTest.qWait(20)
    assert dialog.fit and dialog.pages[0].width() == fitted

    bar = dialog.scroll.verticalScrollBar()
    bar.setValue(bar.maximum())
    QTest.qWait(20)
    assert dialog.page_label.text() == "Trang 3 / 3"
    assert 2 in dialog.rendered
    dialog.reject()
    assert dialog.document is None  # File handle released.

    broken = GuideDialog(guides, "hong", "Tổng quan")
    broken.show()
    QTest.qWait(20)
    assert broken.empty.isVisible() and not broken.scroll.isVisible()
    assert broken.empty.message.text() == "Không mở được file hướng dẫn."
    assert not broken.zoom_in_button.isEnabled()
    broken.reject()

    missing = GuideDialog(guides, "cai_dat", "Cài đặt")
    missing.show()
    QTest.qWait(20)
    assert missing.empty.isVisible() and missing.document is None
    assert missing.empty.title.text() == "Chưa có hướng dẫn cho tab này"
    assert "cai_dat.pdf" in missing.empty.message.text()
    missing.reject()
    """
    )


def test_button_on_every_tab(tmp_path):
    run_python(
        MAKE_PDF
        + f"""
    from pathlib import Path
    from PyQt6.QtWidgets import QApplication
    from xaydungso.application.dashboard import Dashboard
    from xaydungso.application.records import Records
    from xaydungso.application.reminders import Reminders
    from xaydungso.core.config import AppSettings
    from xaydungso.core.paths import data_directory
    from xaydungso.infrastructure.dashboard import SqliteDashboard
    from xaydungso.infrastructure.database import Database
    from xaydungso.infrastructure.pdf_guides import PdfGuides
    from xaydungso.infrastructure.records import SqliteRecords
    from xaydungso.infrastructure.reminders import SqliteReminders
    from xaydungso.presentation.components import PageHeader
    from xaydungso.presentation.main_window import MainWindow

    class NoExport:
        def export(self): return None

    class Background:
        def running(self): return False
        def start(self): pass
        def stop(self): pass

    app = QApplication([])
    folder = Path(r"{tmp_path}")
    make_pdf(folder / "tong_quan.pdf", 1)
    make_pdf(folder / "tinh_toan.pdf", 1)
    database = Database(data_directory() / "xaydungso.sqlite3")
    database.initialize()
    window = MainWindow(AppSettings(), Records(SqliteRecords(database), NoExport()),
                        Reminders(SqliteReminders(database)), Background(), None,
                        Dashboard(SqliteDashboard(database)), tray=False,
                        guides=PdfGuides(folder))
    pages = {{window.dashboard_page, window.records_page, window.reminders_page,
             window.calculator_page}}
    assert set(window.guide_buttons) == pages  # Shown with or without a PDF.
    button = window.guide_buttons[window.dashboard_page]
    assert button.text() == "Hướng dẫn"
    actions = window.dashboard_page.findChild(PageHeader).actions
    assert actions.itemAt(0).widget() is button  # First of the header buttons.

    bare = MainWindow(AppSettings(), Records(SqliteRecords(database), NoExport()),
                      Reminders(SqliteReminders(database)), Background(), None,
                      Dashboard(SqliteDashboard(database)), tray=False)
    assert bare.guide_buttons == {{}}
    for item in (window, bare):
        while item.runner.busy:
            app.processEvents()
    """
    )
