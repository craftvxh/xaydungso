"""SQLite storage for DWG maps (one default at most)."""

import sqlite3
from datetime import UTC, datetime

from xaydungso.domain.maps import Map, path_key
from xaydungso.domain.records import ValidationError
from xaydungso.infrastructure.database import Database


def _map(row: sqlite3.Row) -> Map:
    return Map(
        row["id"],
        row["ten_ban_do"],
        row["duong_dan"],
        bool(row["mac_dinh"]),
        row["created_at"],
        row["updated_at"],
    )


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


def _get(connection, map_id) -> Map:
    row = connection.execute("SELECT * FROM ban_do WHERE id=?", (map_id,)).fetchone()
    if row is None:
        raise ValidationError("Bản đồ không còn tồn tại. Hãy tải lại danh sách.")
    return _map(row)


def _refuse_duplicate(connection, path, own_id=None):
    key = path_key(path)
    for row in connection.execute("SELECT id, duong_dan FROM ban_do"):
        if row["id"] != own_id and path_key(row["duong_dan"]) == key:
            raise ValidationError("File bản đồ này đã có trong danh sách.")


class SqliteMaps:
    def __init__(self, database: Database):
        self.database = database

    def create(self, name: str, path: str) -> Map:
        now = _now()
        with self.database.connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            _refuse_duplicate(connection, path)
            cursor = connection.execute(
                "INSERT INTO ban_do(ten_ban_do,duong_dan,created_at,updated_at) "
                "VALUES (?,?,?,?)",
                (name, path, now, now),
            )
            return _get(connection, cursor.lastrowid)

    def get_by_id(self, map_id: int) -> Map:
        with self.database.connect() as connection:
            return _get(connection, map_id)

    def get_all(self) -> list[Map]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM ban_do ORDER BY mac_dinh DESC, id"
            ).fetchall()
        return [_map(row) for row in rows]

    def update(self, map_id: int, name: str, path: str) -> Map:
        with self.database.connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            _refuse_duplicate(connection, path, map_id)
            connection.execute(
                "UPDATE ban_do SET ten_ban_do=?,duong_dan=?,updated_at=? WHERE id=?",
                (name, path, _now(), map_id),
            )
            return _get(connection, map_id)

    def delete(self, map_id: int) -> None:
        with self.database.connect() as connection, connection:
            connection.execute("DELETE FROM ban_do WHERE id=?", (map_id,))

    def search(self, text: str) -> list[Map]:
        return [item for item in self.get_all() if item.matches(text)]

    def get_default(self) -> Map | None:
        with self.database.connect() as connection:
            row = connection.execute("SELECT * FROM ban_do WHERE mac_dinh=1").fetchone()
        return _map(row) if row else None

    def set_default(self, map_id: int) -> Map:
        with self.database.connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("UPDATE ban_do SET mac_dinh=0 WHERE mac_dinh=1")
            connection.execute(
                "UPDATE ban_do SET mac_dinh=1,updated_at=? WHERE id=?", (_now(), map_id)
            )
            return _get(connection, map_id)  # Missing: raises and rolls back.
