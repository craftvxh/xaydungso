"""AutoCADService against a fake COM server (real AutoCAD: test_autocad_native.py)."""

import os
import subprocess
import sys
import threading
import weakref
from decimal import Decimal

import pytest
import pythoncom
import pywintypes

from xaydungso.application.ports import CadError
from xaydungso.domain.coordinates import CoordinatePoint, to_cad
from xaydungso.infrastructure import autocad
from xaydungso.infrastructure.autocad import AutoCADService

REJECTED = -2147418111  # RPC_E_CALL_REJECTED
UNAVAILABLE = -2147023174  # RPC_S_SERVER_UNAVAILABLE

POINTS = [
    CoordinatePoint(i, Decimal(x), Decimal(y))
    for i, (y, x) in enumerate(
        [
            ("407194.90", "2314219.82"),
            ("407196.10", "2314202.93"),
            ("407191.63", "2314202.41"),
            ("407190.28", "2314219.48"),
        ],
        1,
    )
]
FLAT = [
    407194.90,
    2314219.82,
    407196.10,
    2314202.93,
    407191.63,
    2314202.41,
    407190.28,
    2314219.48,
]


class Fake:
    """IDispatch stand-in: attributes are properties, callables are methods."""

    def __init__(self, log, **members):
        self.__dict__.update(members)
        self.log = log
        self.errors = {}  # member name -> list of HRESULTs to raise first

    def QueryInterface(self, _iid):
        return self

    def GetIDsOfNames(self, _lcid, name):
        if not hasattr(self, name):
            raise pywintypes.com_error(-2147352570, "unknown name", None, None)
        return name

    def Invoke(self, name, _lcid, flags, _result, *args):
        self.log.append((name, *args))
        if self.errors.get(name):
            raise pywintypes.com_error(self.errors[name].pop(0), "", None, None)
        if flags == pythoncom.DISPATCH_PROPERTYPUT:
            setattr(self, name, args[0])
            return None
        value = getattr(self, name)
        return value(*args) if flags == pythoncom.DISPATCH_METHOD else value


class FakeCad:
    def __init__(self):
        self.log = []
        self.open = []
        self.drawn = []
        self.variables = {
            "INSUNITS": 6,
            "EXTMIN": (407000.0, 2314000.0, 0.0),
            "EXTMAX": (408000.0, 2315000.0, 0.0),
        }
        self.state = Fake(self.log, IsQuiescent=True)
        self.documents = Fake(self.log, Item=lambda i: self.open[i], Open=self._open)
        self.documents.Count = 0
        self.app = Fake(
            self.log,
            Documents=self.documents,
            GetAcadState=lambda: self.state,
            ZoomWindow=lambda low, high: None,
            Visible=False,
            HWND=0,
        )

    def add(self, path, read_only=False):
        space = Fake(self.log, AddLightWeightPolyline=self._draw)
        document = Fake(
            self.log,
            FullName=str(path),
            ReadOnly=read_only,
            Activate=lambda: None,
            ActiveSpace=0,
            ModelSpace=space,
            GetVariable=self.variables.__getitem__,
        )
        self.open.append(document)
        self.documents.Count = len(self.open)
        return document

    def _open(self, path, read_only):
        return self.add(path, read_only)

    def _draw(self, vertices):
        line = Fake(self.log, Closed=False, Handle="2A")
        line.vertices = vertices.value
        line.Delete = lambda: self.drawn.remove(line)
        self.drawn.append(line)
        return line

    def calls(self, name):
        return [entry for entry in self.log if entry[0] == name]


@pytest.fixture
def cad(monkeypatch):
    fake = FakeCad()
    monkeypatch.setattr(autocad.pywintypes, "IID", lambda prog_id: prog_id)
    monkeypatch.setattr(autocad.pythoncom, "GetActiveObject", lambda clsid: fake.app)
    monkeypatch.setattr(
        autocad.pythoncom, "CoCreateInstance", lambda *a: pytest.fail("started AutoCAD")
    )
    monkeypatch.setattr(autocad.time, "sleep", lambda seconds: None)
    return fake


@pytest.fixture
def dwg(tmp_path):
    path = tmp_path / "Bản đồ Đồng Nai.dwg"
    path.write_bytes(b"dwg")
    return path


def raise_com(code):
    def call(*_args):
        raise pywintypes.com_error(code, "", None, None)

    return call


def test_to_cad_swaps_axes_and_keeps_order_and_digits():
    assert [f"{x},{y}" for x, y in to_cad(POINTS)] == [
        "407194.90,2314219.82",
        "407196.10,2314202.93",
        "407191.63,2314202.41",
        "407190.28,2314219.48",
    ]


def test_full_flow_never_saves(cad, dwg):
    coordinates = to_cad(POINTS)
    with AutoCADService() as service:
        service.connect()
        result = service.open_document(dwg)
        assert service.check_location(coordinates) == []
        assert service.draw_polygon(coordinates) == "2A"
        service.zoom_to_coordinates(coordinates)
    assert not result.already_open and not result.read_only
    assert cad.calls("Open") == [("Open", str(dwg), False)]
    [line] = cad.drawn
    assert line.vertices == FLAT and line.Closed is True
    [(_, low, high)] = cad.calls("ZoomWindow")
    assert low.value[0] < 407190.28 and high.value[0] > 407196.10
    assert low.value[1] < 2314202.41 and high.value[1] > 2314219.82
    assert cad.open[0].ActiveSpace == 1 and cad.app.Visible is True
    assert not [name for name, *_ in cad.log if "Save" in name]
    assert dwg.read_bytes() == b"dwg"


def test_reuses_open_document_ignoring_case(cad, dwg):
    cad.add("")  # Unsaved drawing.
    cad.add(str(dwg).upper())
    with AutoCADService() as service:
        service.connect()
        result = service.open_document(dwg)
    assert result.already_open and not result.read_only
    assert not cad.calls("Open")
    assert len(cad.calls("Activate")) == 1


def test_open_only_does_not_draw(cad, dwg):
    with AutoCADService() as service:
        service.connect()
        service.open_document(dwg)
    assert cad.drawn == []


def test_starts_autocad_when_not_running(cad, monkeypatch):
    monkeypatch.setattr(autocad.pythoncom, "GetActiveObject", raise_com(-2147221021))
    monkeypatch.setattr(autocad.pythoncom, "CoCreateInstance", lambda *a: cad.app)
    # A starting AutoCAD fails in ways other than "busy" before it is ready.
    cad.app.errors["GetAcadState"] = [REJECTED, -2147352567]
    with AutoCADService() as service:
        service.connect()
    assert cad.app.Visible is True


def test_not_installed(cad, monkeypatch):
    monkeypatch.setattr(autocad.pywintypes, "IID", raise_com(-2147221005))
    with pytest.raises(CadError, match="chưa cài AutoCAD"), AutoCADService() as service:
        service.connect()


def test_start_failure(cad, monkeypatch):
    monkeypatch.setattr(autocad.pythoncom, "GetActiveObject", raise_com(-2147221021))
    monkeypatch.setattr(autocad.pythoncom, "CoCreateInstance", raise_com(-2146959355))
    with pytest.raises(CadError, match="khởi động"), AutoCADService() as service:
        service.connect()


@pytest.mark.parametrize(
    "name, message",
    [("missing.dwg", "Không tìm thấy"), ("map.txt", ".dwg"), ("folder.dwg", "thư mục")],
)
def test_bad_path(cad, tmp_path, name, message):
    (tmp_path / "map.txt").write_text("x")
    (tmp_path / "folder.dwg").mkdir()
    with pytest.raises(CadError, match=message), AutoCADService() as service:
        service.connect()
        service.open_document(tmp_path / name)
    assert not cad.calls("Open")


def test_relative_path_refused(cad):
    with pytest.raises(CadError, match="đầy đủ"):
        autocad.check_dwg("map.dwg")


def test_permission_denied(dwg, monkeypatch):
    def denied(*_args, **_kwargs):
        raise PermissionError

    monkeypatch.setattr(autocad.Path, "open", denied)
    with pytest.raises(CadError, match="quyền"):
        autocad.check_dwg(dwg)


def test_busy_call_is_retried_and_draws_once(cad, dwg):
    with AutoCADService() as service:
        service.connect()
        service.open_document(dwg)
        cad.open[0].ModelSpace.errors["AddLightWeightPolyline"] = [REJECTED, REJECTED]
        service.draw_polygon(to_cad(POINTS))
    assert len(cad.drawn) == 1


def test_unknown_draw_failure_is_not_retried(cad, dwg):
    with pytest.raises(CadError, match="không thực hiện"), AutoCADService() as service:
        service.connect()
        service.open_document(dwg)
        cad.open[0].ModelSpace.errors["AddLightWeightPolyline"] = [-2147352567]
        service.draw_polygon(to_cad(POINTS))
    assert len(cad.calls("AddLightWeightPolyline")) == 1 and cad.drawn == []


def test_unfinished_polyline_is_removed(cad, dwg, monkeypatch):
    original = cad._draw

    def draw(vertices):
        line = original(vertices)
        line.errors["Closed"] = [-2147352567]
        return line

    with pytest.raises(CadError), AutoCADService() as service:
        service.connect()
        service.open_document(dwg)
        cad.open[0].ModelSpace.AddLightWeightPolyline = draw
        service.draw_polygon(to_cad(POINTS))
    assert cad.drawn == []


def test_running_command_times_out(cad, dwg):
    cad.state.IsQuiescent = False
    with pytest.raises(CadError, match="đang bận"):
        with AutoCADService(busy_timeout=0.02) as service:
            service.connect()


def test_autocad_closed_midway(cad, dwg):
    with pytest.raises(CadError, match="Mất kết nối"), AutoCADService() as service:
        service.connect()
        cad.app.errors["Documents"] = [UNAVAILABLE]
        service.open_document(dwg)


@pytest.mark.parametrize(
    "coordinates",
    [
        [],
        to_cad(POINTS[:2]),
        to_cad([POINTS[0], POINTS[1], POINTS[0]]),
        [*to_cad(POINTS), (Decimal("NaN"), Decimal(1))],
    ],
)
def test_invalid_polygon(cad, dwg, coordinates):
    with AutoCADService() as service:
        service.connect()
        service.open_document(dwg)
        with pytest.raises(CadError):
            service.draw_polygon(coordinates)
    assert cad.drawn == []


def test_requires_connection_and_document(cad, dwg):
    with AutoCADService() as service:
        with pytest.raises(CadError, match="kết nối"):
            service.open_document(dwg)
        service.connect()
        with pytest.raises(CadError, match="Chưa mở"):
            service.draw_polygon(to_cad(POINTS))


@pytest.mark.parametrize(
    "changes, expected",
    [
        ({"INSUNITS": 0}, None),
        ({"INSUNITS": 4}, "không phải mét"),
        ({"EXTMIN": (1e20, 1e20, 1e20), "EXTMAX": (-1e20,) * 3}, "chưa có đối tượng"),
        ({"EXTMAX": (407100.0, 2315000.0, 0.0)}, "ngoài phạm vi"),
        (
            {
                "EXTMIN": (2314000.0, 407000.0, 0.0),
                "EXTMAX": (2315000.0, 408000.0, 0.0),
            },
            "đổi trục",
        ),
    ],
)
def test_location_warnings(cad, dwg, changes, expected):
    cad.variables.update(changes)
    with AutoCADService() as service:
        service.connect()
        service.open_document(dwg)
        warnings = service.check_location(to_cad(POINTS))
    if expected is None:
        assert warnings == []
    else:
        [warning] = warnings
        assert expected in warning


def test_com_is_released_on_the_calling_thread_even_on_error(cad, dwg, monkeypatch):
    events = []
    monkeypatch.setattr(
        autocad.pythoncom,
        "CoInitialize",
        lambda: events.append(("init", threading.get_ident())),
    )

    def uninitialize():
        assert pointer() is None  # Nothing may outlive COM on this thread.
        events.append(("uninit", threading.get_ident()))

    monkeypatch.setattr(autocad.pythoncom, "CoUninitialize", uninitialize)
    space = Fake([], AddLightWeightPolyline=None)
    space.errors["AddLightWeightPolyline"] = [-2147352567]
    pointer = weakref.ref(space)
    holder = [space]
    del space
    caught = []

    def job():
        try:
            with AutoCADService() as service:
                service.connect()
                service.open_document(dwg)
                cad.open[0].ModelSpace = holder.pop()
                # Hand the only reference to the service.
                document = cad.open[0]
                document.Invoke, original = None, document.Invoke

                def invoke(name, *args):
                    value = original(name, *args)
                    if name == "ModelSpace":
                        document.ModelSpace = None
                    return value

                document.Invoke = invoke
                service.draw_polygon(to_cad(POINTS))
        except BaseException as error:
            caught.append(error)  # Kept alive, as TaskRunner does.

    thread = threading.Thread(target=job)
    thread.start()
    thread.join()
    assert isinstance(caught[0], CadError)
    assert [name for name, _ in events] == ["init", "uninit"]
    assert len({ident for _, ident in events}) == 1


def test_logs_hold_no_path_or_coordinates(cad, dwg, caplog):
    caplog.set_level("DEBUG")
    with pytest.raises(CadError), AutoCADService() as service:
        service.connect()
        service.open_document(dwg)
        cad.open[0].ModelSpace.errors["AddLightWeightPolyline"] = [-2147352567]
        service.draw_polygon(to_cad(POINTS))
    assert "AddLightWeightPolyline" in caplog.text
    assert dwg.name not in caplog.text and "407194" not in caplog.text


def test_worker_does_not_load_com():
    code = (
        "import sys, xaydungso.worker, xaydungso.app;"
        "assert 'xaydungso.infrastructure.autocad' not in sys.modules"
    )
    subprocess.run(
        [sys.executable, "-c", code],
        check=True,
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
    )
