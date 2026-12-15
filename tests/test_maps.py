"""DWG maps: migration, SQLite repository and MapService with a fake AutoCAD."""

import builtins
import ctypes
import io
import sqlite3
import time
from pathlib import Path

import pytest

from xaydungso.application.maps import MapService, file_status
from xaydungso.application.ports import CadDocument, CadError
from xaydungso.domain.maps import MapStatus, clean_path, path_key
from xaydungso.domain.records import RecordData, ValidationError
from xaydungso.infrastructure.database import MIGRATIONS, Database
from xaydungso.infrastructure.maps import SqliteMaps
from xaydungso.infrastructure.records import SqliteRecords


class FakeCad:
    """Records calls; drawing or saving would raise AttributeError."""

    def __init__(self, error=None):
        self.calls, self.error = [], error

    def __enter__(self):
        self.calls.append("enter")
        return self

    def __exit__(self, *_):
        self.calls.append("exit")

    def connect(self):
        self.calls.append("connect")
        if self.error:
            raise self.error

    def open_document(self, path):
        self.calls.append(("open", str(path)))
        return CadDocument(already_open=False, read_only=False)


@pytest.fixture
def cad():
    return FakeCad()


@pytest.fixture
def service(database, cad):
    return MapService(SqliteMaps(database), lambda: cad)


@pytest.fixture
def dwg(tmp_path):
    def make(name="Tờ bản đồ.dwg"):
        path = tmp_path / name
        path.write_bytes(b"dwg")
        return str(path)

    return make


def test_upgrade_from_version_7_keeps_data(tmp_path):
    path = tmp_path / "old.sqlite3"
    old = Database(path, MIGRATIONS[:7])
    old.initialize()
    SqliteRecords(old).save(RecordData(record_code="A1", applicant_name="An"))
    new = Database(path)
    new.initialize()
    assert [r.data.record_code for r in SqliteRecords(new).list()] == ["A1"]
    assert SqliteMaps(new).get_all() == []
    with new.connect() as connection:
        columns = [
            row["name"] for row in connection.execute("PRAGMA table_info(ban_do)")
        ]
    assert columns == [
        "id",
        "ten_ban_do",
        "duong_dan",
        "mac_dinh",
        "created_at",
        "updated_at",
    ]


def test_create_and_restart(database, service, dwg):
    created = service.create("  Tờ 12 ", dwg())
    assert created.name == "Tờ 12" and not created.is_default
    assert created.created_at == created.updated_at != ""
    service.set_default(created.id)
    again = Database(database.path)
    again.initialize()
    [item] = MapService(SqliteMaps(again), None).list()
    assert item.map.id == created.id and item.map.path == dwg()
    assert item.map.is_default and item.status is MapStatus.AVAILABLE


def test_file_is_not_copied(database, service, dwg, tmp_path):
    service.create("Bản đồ", dwg())
    assert [path.name for path in tmp_path.rglob("*.dwg")] == ["Tờ bản đồ.dwg"]


@pytest.mark.parametrize("name", ["", "  \n"])
def test_name_required(service, dwg, name):
    with pytest.raises(ValidationError, match="Tên bản đồ"):
        service.create(name, dwg())


@pytest.mark.parametrize("path", ["", "map.dwg", r"\map.dwg", "D:map.dwg"])
def test_path_must_be_absolute(path):
    with pytest.raises(ValidationError, match="đầy đủ"):
        clean_path(path)


def test_extension_and_existence(service, dwg, tmp_path):
    with pytest.raises(ValidationError, match="phần mở rộng"):
        service.create("A", dwg("map.dxf"))
    with pytest.raises(ValidationError, match="Không tìm thấy"):
        service.create("A", str(tmp_path / "missing.dwg"))
    (tmp_path / "folder.dwg").mkdir()
    with pytest.raises(ValidationError, match="Không tìm thấy"):
        service.create("A", str(tmp_path / "folder.dwg"))
    assert service.list() == []


def test_path_is_normalized(service, dwg, tmp_path):
    path = dwg()
    quoted = f' "{path.replace(chr(92), "/")}" '
    assert service.create("A", quoted).path == path
    other = dwg("B.DWG")
    assert service.create("B", str(tmp_path / "x" / ".." / "B.DWG")).path == other


@pytest.mark.parametrize(
    "variant",
    [
        str,
        str.upper,  # Includes Vietnamese letters, which NOCASE would miss.
        lambda path: path.replace("\\", "/"),
        lambda path: str(Path(path).parent / "." / Path(path).name),
    ],
)
def test_duplicate_path_refused(service, dwg, variant):
    path = dwg("Đường Ắc Quy.dwg")
    service.create("A", path)
    with pytest.raises(ValidationError, match="đã có"):
        service.create("B", variant(path))
    assert len(service.list()) == 1
    assert path_key(variant(path)) == path_key(path)


def test_short_8_3_path_is_the_same_file(service, dwg):
    path = dwg("Ban do dia chinh rat dai.dwg")
    buffer = ctypes.create_unicode_buffer(1024)
    ctypes.windll.kernel32.GetShortPathNameW(path, buffer, 1024)
    if buffer.value.lower() == path.lower():
        pytest.skip("8.3 names are disabled on this drive")
    assert service.create("A", buffer.value).path.endswith("rat dai.dwg")
    with pytest.raises(ValidationError, match="đã có"):
        service.create("B", path)


def test_rename_keeps_id_and_created_at(service, dwg):
    first = service.create("A", dwg())
    time.sleep(0.05)  # The Windows clock advances in ~15 ms steps.
    changed = service.update(first.id, "B", first.path)
    assert (changed.id, changed.created_at, changed.path) == (
        first.id,
        first.created_at,
        first.path,
    )
    assert changed.name == "B" and changed.updated_at > first.updated_at


def test_rename_works_while_file_is_missing(service, dwg):
    item = service.create("A", dwg())
    Path(item.path).unlink()
    assert service.update(item.id, "B", item.path).name == "B"


def test_change_path(service, dwg, tmp_path):
    item = service.create("A", dwg("a.dwg"))
    service.set_default(item.id)
    changed = service.update(item.id, "A", dwg("b.dwg"))
    assert changed.id == item.id and changed.path.endswith("b.dwg")
    assert changed.is_default  # Editing does not touch the default.
    with pytest.raises(ValidationError, match="Không tìm thấy"):
        service.update(item.id, "A", str(tmp_path / "c.dwg"))
    service.create("Other", dwg("other.dwg"))
    with pytest.raises(ValidationError, match="đã có"):
        service.update(item.id, "A", dwg("OTHER.dwg"))
    assert service.get(item.id) == changed


def test_update_missing_entry(service, dwg):
    with pytest.raises(ValidationError, match="không còn tồn tại"):
        service.update(99, "A", dwg())


def test_delete_keeps_file(service, dwg):
    item = service.create("A", dwg())
    service.delete(item.id)
    assert service.list() == []
    assert Path(item.path).read_bytes() == b"dwg"
    service.delete(item.id)  # Already gone: nothing to do.


def test_default_is_unique_and_can_change(service, dwg):
    assert service.get_default() is None
    a, b = service.create("A", dwg("a.dwg")), service.create("B", dwg("b.dwg"))
    service.set_default(a.id)
    assert service.get_default().id == a.id
    service.set_default(b.id)
    service.set_default(b.id)
    assert service.get_default().id == b.id
    assert [i.map.id for i in service.list() if i.map.is_default] == [b.id]


def test_failed_default_change_keeps_old_default(service, dwg):
    item = service.create("A", dwg())
    service.set_default(item.id)
    with pytest.raises(ValidationError):
        service.set_default(99)
    assert service.get_default().id == item.id


def test_database_refuses_second_default(database, service, dwg):
    service.create("A", dwg("a.dwg"))
    service.create("B", dwg("b.dwg"))
    with pytest.raises(sqlite3.IntegrityError), database.connect() as connection:
        connection.execute("UPDATE ban_do SET mac_dinh=1")


def test_delete_default_leaves_none(service, dwg):
    a = service.create("A", dwg("a.dwg"))
    service.create("B", dwg("b.dwg"))
    service.set_default(a.id)
    service.delete(a.id)
    assert service.get_default() is None and len(service.list()) == 1


def test_search(service, dwg):
    service.create("Đồng Nai", dwg("a.dwg"))
    service.create("Khác", dwg("TỜ 9.dwg"))
    assert [i.map.name for i in service.list("đồng")] == ["Đồng Nai"]
    assert [i.map.name for i in service.list("tờ 9")] == ["Khác"]
    assert service.list("không có") == [] and len(service.list("  ")) == 2


def test_missing_file_keeps_entry(service, dwg):
    item = service.create("A", dwg())
    Path(item.path).unlink()
    [listed] = service.list()
    assert listed.status is MapStatus.MISSING and listed.map == item


def test_permission_denied(service, cad, dwg, monkeypatch):
    item = service.create("A", dwg())
    original = io.open

    def guarded(file, *args, **kwargs):
        if str(file).endswith(".dwg"):
            raise PermissionError
        return original(file, *args, **kwargs)

    monkeypatch.setattr(io, "open", guarded)
    assert builtins.open is not guarded
    assert file_status(item.path) is MapStatus.DENIED
    assert service.list()[0].status is MapStatus.DENIED
    with pytest.raises(ValidationError, match="quyền"):
        service.open(item.id)
    assert cad.calls == []


def test_open_does_not_draw(service, cad, dwg):
    item = service.create("A", dwg())
    result = service.open(item.id)
    assert not result.read_only and not result.already_open
    assert cad.calls == ["enter", "connect", ("open", item.path), "exit"]


def test_open_missing_file_never_starts_autocad(service, cad, dwg):
    item = service.create("A", dwg())
    Path(item.path).unlink()
    with pytest.raises(ValidationError, match="Không tìm thấy"):
        service.open(item.id)
    assert cad.calls == []


def test_open_failure_releases_autocad(database, dwg):
    cad = FakeCad(CadError("chưa cài"))
    service = MapService(SqliteMaps(database), lambda: cad)
    item = service.create("A", dwg())
    with pytest.raises(CadError):
        service.open(item.id)
    assert cad.calls[-1] == "exit"
