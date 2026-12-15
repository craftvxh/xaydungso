"""Drive the installed AutoCAD through COM. Never calls Save or SaveAs.

Import this module only where AutoCAD is needed: the reminder worker shares the
same executable and must not load COM.
"""

import logging
import os
import time
import traceback
from collections.abc import Sequence
from pathlib import Path

import pythoncom
import pywintypes
import win32con
import win32gui
from win32com.client import VARIANT

from xaydungso.application.ports import CadDocument, CadError
from xaydungso.domain.coordinates import CadCoordinate

logger = logging.getLogger(__name__)

PROG_ID = "AutoCAD.Application"  # Version-independent.
AC_MODEL_SPACE = 1
UNITS_UNSET, UNITS_METRES = 0, 6


def _hresult(code: int) -> int:
    """pywin32 reports HRESULTs as signed 32-bit integers."""
    return code - (1 << 32)


# The server refused the call before running it, so repeating it is safe.
BUSY = {_hresult(0x80010001), _hresult(0x8001010A)}
GONE = {_hresult(code) for code in (0x800706BA, 0x800706BE, 0x80010108, 0x80010007)}

NOT_INSTALLED = "Máy này chưa cài AutoCAD (hoặc AutoCAD chưa đăng ký với Windows)."
BUSY_MESSAGE = (
    "AutoCAD đang bận hoặc đang mở hộp thoại/chạy lệnh. Hãy hoàn tất thao tác "
    "trong AutoCAD rồi thử lại."
)
GONE_MESSAGE = "Mất kết nối với AutoCAD (có thể đã bị đóng). Hãy thử lại."


def check_dwg(path: str | os.PathLike) -> Path:
    path = Path(path)
    if not path.is_absolute() or path.suffix.lower() != ".dwg":
        raise CadError("Chọn file bản đồ .dwg có đường dẫn đầy đủ.")
    try:
        # Not Path.is_file(): it would hide "permission denied" as "missing".
        path.stat()
        if path.is_dir():
            raise CadError("Đường dẫn bản đồ là thư mục, không phải file .dwg.")
        with path.open("rb"):
            pass
    except FileNotFoundError:
        raise CadError("Không tìm thấy file bản đồ DWG.") from None
    except PermissionError:
        raise CadError("Không có quyền đọc file bản đồ DWG.") from None
    except OSError:
        raise CadError("Không đọc được file bản đồ DWG.") from None
    return path


def _same_file(first: str, second: str) -> bool:
    if os.path.normcase(os.path.abspath(first)) == os.path.normcase(
        os.path.abspath(second)
    ):
        return True
    try:
        return os.path.samefile(first, second)  # Mapped drives, short names.
    except OSError:
        return False


def _doubles(values: Sequence[float]) -> VARIANT:
    return VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, values)


def _numbers(coordinates: Sequence[CadCoordinate]) -> list[tuple[float, float]]:
    # COM takes doubles; this is the only place Decimal precision is left behind.
    if any(not value.is_finite() for pair in coordinates for value in pair):
        raise CadError("Danh sách tọa độ có giá trị không hợp lệ.")
    numbers = [(float(x), float(y)) for x, y in coordinates]
    if len(set(numbers)) < 3:
        raise CadError("Cần ít nhất 3 điểm tọa độ khác nhau để vẽ thửa đất.")
    return numbers


class AutoCADService:
    """Use as a context manager, entirely on one thread:

    with AutoCADService() as cad:
        cad.connect()
        cad.open_document(path)
        cad.draw_polygon(coordinates)
        cad.zoom_to_coordinates(coordinates)

    Leaving the block releases COM and leaves AutoCAD open for the user.
    """

    def __init__(self, busy_timeout: float = 15, start_timeout: float = 120):
        self.busy_timeout = busy_timeout
        self.start_timeout = start_timeout
        self._app = None
        self._document = None

    def __enter__(self):
        pythoncom.CoInitialize()
        return self

    def __exit__(self, kind, error, trace):
        self._app = self._document = None
        # Frames kept alive by the exception may hold COM pointers; drop them on
        # this thread, before COM is uninitialized.
        while error is not None:
            traceback.clear_frames(error.__traceback__)
            error = error.__context__
        pythoncom.CoUninitialize()

    # Use cases

    def connect(self) -> None:
        """Attach to the running AutoCAD, or start the installed one."""
        try:
            clsid = pywintypes.IID(PROG_ID)
        except pywintypes.com_error:
            raise CadError(NOT_INSTALLED) from None
        try:
            self._app = pythoncom.GetActiveObject(clsid).QueryInterface(
                pythoncom.IID_IDispatch
            )
            timeout = self.busy_timeout
        except pywintypes.com_error:
            logger.info("Starting AutoCAD")
            try:
                self._app = pythoncom.CoCreateInstance(
                    clsid,
                    None,
                    pythoncom.CLSCTX_LOCAL_SERVER,
                    pythoncom.IID_IDispatch,
                )
            except pywintypes.com_error as error:
                logger.warning(
                    "AutoCAD did not start (%#x)", error.hresult & 0xFFFFFFFF
                )
                raise CadError(
                    "Không khởi động được AutoCAD. Hãy mở AutoCAD thủ công rồi thử lại."
                ) from None
            timeout = self.start_timeout
        self._wait_ready(timeout)
        self._show()

    def open_document(self, path: str | os.PathLike) -> CadDocument:
        """Activate the drawing, reusing it if open, else opening it for writing.

        AutoCAD still opens a file read-only when it cannot write it (Read-only
        attribute, in use elsewhere); `read_only` reports that.
        """
        path = check_dwg(path)
        self._wait_ready(self.busy_timeout)
        documents = self._get(self._require_app(), "Documents")
        document = self._find_open(documents, path)
        reused = document is not None
        if document is None:
            document = self._call(documents, "Open", str(path), False)
        self._call(document, "Activate")
        self._document = document
        self._show()
        return CadDocument(
            already_open=reused, read_only=bool(self._get(document, "ReadOnly"))
        )

    def check_location(self, coordinates: Sequence[CadCoordinate]) -> list[str]:
        """Warnings about units and position; call before drawing. Changes nothing."""
        numbers = _numbers(coordinates)
        warnings = []
        if self._variable("INSUNITS") not in (UNITS_UNSET, UNITS_METRES):
            warnings.append("Đơn vị của bản vẽ không phải mét. Hãy kiểm tra lại.")
        low, high = self._variable("EXTMIN"), self._variable("EXTMAX")
        if low[0] > high[0]:  # AutoCAD's marker for an empty drawing.
            warnings.append("Bản vẽ chưa có đối tượng nào để đối chiếu vị trí.")
            return warnings

        def inside(points):
            return all(
                low[0] <= x <= high[0] and low[1] <= y <= high[1] for x, y in points
            )

        if not inside(numbers):
            if inside([(y, x) for x, y in numbers]):
                warnings.append(
                    "Thửa đất nằm ngoài bản vẽ nhưng sẽ nằm trong nếu đổi trục X, Y. "
                    "Hãy kiểm tra thứ tự cột hoặc hệ trục của bản đồ."
                )
            else:
                warnings.append(
                    "Thửa đất nằm ngoài phạm vi bản vẽ. Hãy kiểm tra bản đồ và hệ tọa độ."
                )
        return warnings

    def draw_polygon(self, coordinates: Sequence[CadCoordinate]) -> str:
        """Add one closed polyline to model space (WCS); returns its handle."""
        numbers = _numbers(coordinates)
        document = self._require_document()
        self._wait_ready(self.busy_timeout)
        space = self._get(document, "ModelSpace")
        flat = [value for pair in numbers for value in pair]
        polyline = self._call(space, "AddLightWeightPolyline", _doubles(flat))
        try:
            self._put(polyline, "Closed", True)
            return self._get(polyline, "Handle")
        except CadError:
            try:  # Do not leave an open outline behind.
                self._call(polyline, "Delete")
            except CadError:
                logger.warning("Could not remove the unfinished polyline")
            raise

    def zoom_to_coordinates(self, coordinates: Sequence[CadCoordinate]) -> None:
        numbers = _numbers(coordinates)
        document = self._require_document()
        self._wait_ready(self.busy_timeout)
        self._call(document, "Activate")
        self._put(document, "ActiveSpace", AC_MODEL_SPACE)
        xs, ys = zip(*numbers, strict=True)
        margin = max(max(xs) - min(xs), max(ys) - min(ys)) * 0.25
        self._call(
            self._require_app(),
            "ZoomWindow",
            _doubles([min(xs) - margin, min(ys) - margin, 0.0]),
            _doubles([max(xs) + margin, max(ys) + margin, 0.0]),
        )
        self._show()

    # AutoCAD state

    def _require_app(self):
        if self._app is None:
            raise CadError("Chưa kết nối với AutoCAD.")
        return self._app

    def _require_document(self):
        if self._document is None:
            raise CadError("Chưa mở bản đồ trong AutoCAD.")
        return self._document

    def _variable(self, name):
        return self._call(self._require_document(), "GetVariable", name)

    def _find_open(self, documents, path):
        for index in range(self._get(documents, "Count")):
            document = self._call(documents, "Item", index)
            name = self._get(document, "FullName")  # Empty for unsaved drawings.
            if name and _same_file(name, str(path)):
                return document
        return None

    def _wait_ready(self, timeout):
        """Wait until AutoCAD runs no command and shows no modal dialog."""
        app = self._require_app()
        deadline = time.monotonic() + timeout
        while True:
            try:
                state = self._invoke(app, "GetAcadState", pythoncom.DISPATCH_METHOD, ())
                if self._invoke(
                    state, "IsQuiescent", pythoncom.DISPATCH_PROPERTYGET, ()
                ):
                    return
            except pywintypes.com_error as error:
                # Reading state changes nothing, so any failure may be retried
                # (a starting AutoCAD fails in several ways) unless it is gone.
                if error.hresult in GONE:
                    raise CadError(GONE_MESSAGE) from None
            if time.monotonic() >= deadline:
                raise CadError(BUSY_MESSAGE)
            time.sleep(0.25)

    def _show(self):
        app = self._require_app()
        self._put(app, "Visible", True)
        window = self._get(app, "HWND")
        try:
            if win32gui.IsIconic(window):
                win32gui.ShowWindow(window, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(window)
        except pywintypes.error:
            pass  # Windows may refuse focus changes; AutoCAD is visible anyway.

    # COM calls: raw IDispatch, because win32com's dynamic wrapper turns "busy"
    # into a misleading AttributeError.

    def _get(self, target, name):
        return self._retry(target, name, pythoncom.DISPATCH_PROPERTYGET, ())

    def _put(self, target, name, value):
        self._retry(target, name, pythoncom.DISPATCH_PROPERTYPUT, (value,))

    def _call(self, target, name, *args):
        return self._retry(target, name, pythoncom.DISPATCH_METHOD, args)

    @staticmethod
    def _invoke(target, name, flags, args):
        dispid = target.GetIDsOfNames(0, name)
        wants_result = flags != pythoncom.DISPATCH_PROPERTYPUT
        return target.Invoke(dispid, 0, flags, wants_result, *args)

    def _retry(self, target, name, flags, args):
        deadline = time.monotonic() + self.busy_timeout
        while True:
            try:
                return self._invoke(target, name, flags, args)
            except pywintypes.com_error as error:
                if error.hresult in GONE:
                    raise CadError(GONE_MESSAGE) from None
                if error.hresult not in BUSY:
                    logger.warning(
                        "AutoCAD %s failed (%#x)", name, error.hresult & 0xFFFFFFFF
                    )
                    raise CadError(
                        "AutoCAD không thực hiện được thao tác. Hãy kiểm tra bản vẽ "
                        "trong AutoCAD rồi thử lại."
                    ) from None
            if time.monotonic() >= deadline:
                raise CadError(BUSY_MESSAGE)
            time.sleep(0.25)
