"""Fluent navigation into the record and reminder use cases."""

import logging

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QColor, QCursor, QIcon
from PyQt6.QtWidgets import QApplication, QSystemTrayIcon
from qfluentwidgets import FluentWindow, NavigationItemPosition, qrouter

from xaydungso.core.config import AppSettings
from xaydungso.presentation.calculator_page import CalculatorPage
from xaydungso.presentation.coordinates_page import CoordinatesPage
from xaydungso.presentation.dashboard import DashboardPage
from xaydungso.presentation.guide_viewer import add_guide
from xaydungso.presentation.icons import LOGO, Icon
from xaydungso.presentation.pages import RecordsPage, RemindersPage
from xaydungso.presentation.settings import SettingsPage
from xaydungso.presentation.shell import (
    SolidNavItem,
    nav_badge,
    nav_group,
    set_badge,
    style_shell,
)
from xaydungso.presentation.tasks import TaskRunner
from xaydungso.presentation.templates_page import TemplatesPage
from xaydungso.presentation.theme import COLORS
from xaydungso.presentation.tray import AppTray

logger = logging.getLogger(__name__)


class MainWindow(FluentWindow):
    def _normalBackgroundColor(self):
        # Behind the content panel's rounded corner: same tint as the chrome.
        return QColor(COLORS["sidebar"])

    def __init__(
        self,
        settings: AppSettings,
        records,
        reminders,
        background,
        output_path,
        dashboard,
        user_settings=None,
        templates=None,
        diagnostics=None,
        startup=None,
        tray=None,
        maps=None,
        extraction=None,
        guides=None,
    ):
        super().__init__()
        self.setMicaEffectEnabled(False)
        self.setCustomBackgroundColor(COLORS["sidebar"], COLORS["sidebar"])
        self.setWindowTitle(settings.window_title)
        self.setWindowIcon(QIcon(str(LOGO)))
        style_shell(self, settings.window_title)
        self.resize(settings.window_width, settings.window_height)
        self.center_on_screen()
        # Keep the navigation panel expanded by default; the menu button still collapses it.
        self.navigationInterface.setExpandWidth(220)
        self.navigationInterface.setMinimumExpandWidth(0)
        self.navigationInterface.expand(useAni=False)
        # Pages switch instantly: Fluent's pop-up slide (76 px from below over
        # 300 ms) repaints the whole page every frame and looks jerky.
        self.stackedWidget.setAnimationEnabled(False)
        self.runner = TaskRunner(self)
        self.dashboard_page = DashboardPage(dashboard, self.runner, self)
        self.records_page = RecordsPage(records, self.runner, output_path, self)
        self.reminders_page = RemindersPage(
            reminders, records, background, self.runner, self, templates
        )
        nav_group(self, "Quản lý")
        self.addSubInterface(self.dashboard_page, Icon.HOME, "Tổng quan")
        self.addSubInterface(self.records_page, Icon.FOLDER, "Quản lý hồ sơ")
        self.addSubInterface(self.reminders_page, Icon.RINGER, "Nhắc nhở")
        nav_group(self, "Công cụ")
        self.coordinates_page = None
        if maps is not None:
            self.coordinates_page = CoordinatesPage(maps, extraction, self)
            self.addSubInterface(self.coordinates_page, Icon.SCAN, "Trích xuất tọa độ")
        self.calculator_page = CalculatorPage(self)
        self.addSubInterface(self.calculator_page, Icon.CALCULATOR, "Tính toán")
        # Cài đặt → Ứng dụng: X hides to the tray (default) or quits.
        self.close_to_tray = True
        if user_settings is not None:
            try:
                self.close_to_tray = user_settings.load().close_to_tray
            except RuntimeError:
                logger.warning("Settings unreadable; X hides to the tray")
            self.settings_page = SettingsPage(
                user_settings,
                self.runner,
                output_path,
                self,
                diagnostics=diagnostics,
                export=records.export,
                startup=startup,
            )
            self.addSubInterface(
                self.settings_page,
                Icon.SETTING,
                "Cài đặt",
                NavigationItemPosition.BOTTOM,
            )
            self.settings_page.close_to_tray_changed.connect(
                lambda value: setattr(self, "close_to_tray", value)
            )
        self.records_badge = nav_badge(self, self.records_page)
        self.reminders_badge = nav_badge(self, self.reminders_page, alert=True)
        self.dashboard_page.loaded.connect(self._badges)
        self.switchTo(self.dashboard_page)
        self.dashboard_page.open_records.connect(
            lambda: self.switchTo(self.records_page)
        )
        self.dashboard_page.open_reminders.connect(
            lambda: self.switchTo(self.reminders_page)
        )
        self.dashboard_page.add_record.connect(self._add_record)
        if templates is not None:
            # Shown inside the Nhắc nhở tab (no sidebar item of its own).
            self.templates_page = TemplatesPage(templates, self.runner, self)
            self.stackedWidget.addWidget(self.templates_page)
            self.reminders_page.open_templates.connect(
                lambda: self.switchTo(self.templates_page)
            )
            self.templates_page.back.connect(self._back_to_reminders)
        else:
            self.reminders_page.settings_button.hide()
        self._add_guides(guides)
        self.dashboard_page.open_record.connect(self._open_record)
        self.records_page.changed.connect(self.reminders_page.refresh)
        self.records_page.changed.connect(self.dashboard_page.refresh)
        self.reminders_page.changed.connect(self.dashboard_page.refresh)
        self.stackedWidget.currentChanged.connect(self._page_changed)
        self.records_page.remind.connect(self._remind)
        # Tray icon (None = when Windows offers one): X hides, Thoát quits.
        self.quitting = False
        self.tray = None
        if QSystemTrayIcon.isSystemTrayAvailable() if tray is None else tray:
            self.tray = AppTray(self, self.quit_app)
            self.tray.show()
            QApplication.instance().setQuitOnLastWindowClosed(False)

    def addSubInterface(
        self, interface, icon, text, position=NavigationItemPosition.TOP, **_
    ):
        """As FluentWindow's, with the design's own navigation item."""
        interface.setProperty("isStackedTransparent", False)
        self.stackedWidget.addWidget(interface)
        key = interface.objectName()
        item = SolidNavItem(icon, text, self.navigationInterface)
        self.navigationInterface.addWidget(
            key, item, lambda: self.switchTo(interface), position, text
        )
        if self.stackedWidget.count() == 1:
            self.stackedWidget.currentChanged.connect(self._onCurrentInterfaceChanged)
            self.navigationInterface.setCurrentItem(key)
            qrouter.setDefaultRouteKey(self.stackedWidget, key)
        self._updateStackedBackground()
        return item

    def center_on_screen(self):
        """Open centred on the screen under the mouse (work area, no taskbar)."""
        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        frame = self.frameGeometry()
        frame.moveCenter(area.center())
        # Never push the title bar above the work area on small screens.
        self.move(max(frame.left(), area.left()), max(frame.top(), area.top()))

    def bring_to_front(self):
        """Show the window again (tray double-click, or a second launch)."""
        logger.info("Window shown again")
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        self.raise_()
        self.activateWindow()

    def quit_app(self):
        """Really close (tray Thoát); stays open if data work is still running."""
        logger.info("Quit requested")
        self.quitting = True
        if self.close():
            if self.tray is not None:
                self.tray.hide()
            QApplication.instance().quit()
        else:
            self.quitting = False
            self.bring_to_front()  # Shows why it cannot close yet.

    def _add_guides(self, guides):
        """Hướng dẫn button on each tab whose PDF is in guides/ (see ui.md)."""
        self.guide_buttons = {}
        tabs = [
            (self.dashboard_page, "tong_quan", "Tổng quan"),
            (self.records_page, "ho_so", "Quản lý hồ sơ"),
            (self.reminders_page, "nhac_nho", "Nhắc nhở"),
            (getattr(self, "templates_page", None), "nhac_nho", "Nhắc nhở"),
            (self.coordinates_page, "toa_do", "Trích xuất tọa độ"),
            (self.calculator_page, "tinh_toan", "Tính toán"),
            (getattr(self, "settings_page", None), "cai_dat", "Cài đặt"),
        ]
        for page, name, title in tabs:
            if page is not None:
                button = add_guide(page, guides, name, title)
                if button is not None:
                    self.guide_buttons[page] = button

    def _badges(self, snapshot):
        # Same figures as the Dashboard cards: open records, reminders due today.
        set_badge(self.records_badge, snapshot.incomplete_records)
        set_badge(self.reminders_badge, snapshot.todays_reminders)

    def _back_to_reminders(self):
        self.switchTo(self.reminders_page)
        self.reminders_page.refresh()

    def _add_record(self):
        self.switchTo(self.records_page)
        self.records_page.edit(None)

    def _open_record(self, record_id):
        self.switchTo(self.records_page)
        self.records_page.focus_record(record_id)

    def _remind(self, record):
        self.switchTo(self.reminders_page)
        self.reminders_page.edit(record=record)

    def _page_changed(self, *_):
        page = self.stackedWidget.currentWidget()
        if page is self.dashboard_page:
            self.dashboard_page.refresh()
        elif page is self.reminders_page:
            self.reminders_page.refresh()  # Its timer only polls while shown.
        elif page is not None and page is self.coordinates_page:
            # Files may have been moved since: check them when shown.
            self.coordinates_page.refresh()

    def closeEvent(self, event):
        if self.tray is not None and not self.quitting and not self.close_to_tray:
            # Chạy nền off: X quits, with the same busy checks as Thoát.
            event.ignore()
            QTimer.singleShot(0, self.quit_app)
            return
        if self.tray is not None and not self.quitting:
            event.ignore()
            self.hide()
            logger.info("Window hidden to the tray")
            return
        if self.runner.busy:
            self.stackedWidget.currentWidget().feedback.setText(
                "Đang xử lý dữ liệu. Vui lòng đợi hoàn tất rồi đóng cửa sổ."
            )
            event.ignore()
            return
        if self.coordinates_page is not None and self.coordinates_page.runner.busy:
            self.switchTo(self.coordinates_page)
            self.coordinates_page.feedback.setText(
                "Đang làm việc với AutoCAD hoặc bản đồ. Hãy kiểm tra hộp thoại trong "
                "AutoCAD, đợi hoàn tất rồi đóng cửa sổ."
            )
            event.ignore()
            return
        self.dashboard_page.timer.stop()
        self.reminders_page.timer.stop()
        super().closeEvent(event)
