"""Слой доступа к данным: подключение, инициализация схемы, выборки."""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def connect(db_path: str | Path) -> sqlite3.Connection:
    """Открывает соединение с SQLite, включает внешние ключи и Row-фабрику."""
    con = sqlite3.connect(str(db_path), detect_types=sqlite3.PARSE_DECLTYPES)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def init_db(db_path: str | Path) -> None:
    """Создаёт схему БД, если таблиц ещё нет."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    con = connect(db_path)
    try:
        con.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        con.commit()
    finally:
        con.close()


def table_exists(con: sqlite3.Connection, name: str) -> bool:
    row = con.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
    ).fetchone()
    return row is not None


# --- выборки -----------------------------------------------------------------

def list_departments(con: sqlite3.Connection) -> list[sqlite3.Row]:
    return con.execute("SELECT * FROM departments ORDER BY name").fetchall()


def get_department(con: sqlite3.Connection, department_id: int) -> sqlite3.Row | None:
    return con.execute("SELECT * FROM departments WHERE id = ?", (department_id,)).fetchone()


def list_users(con: sqlite3.Connection, department_id: int | None = None) -> list[sqlite3.Row]:
    sql = "SELECT u.*, d.name AS department_name FROM users u JOIN departments d ON d.id = u.department_id"
    params: tuple = ()
    if department_id is not None:
        sql += " WHERE u.department_id = ?"
        params = (department_id,)
    sql += " ORDER BY u.full_name"
    return con.execute(sql, params).fetchall()


def get_user(con: sqlite3.Connection, user_id: int) -> sqlite3.Row | None:
    return con.execute(
        "SELECT u.*, d.name AS department_name FROM users u JOIN departments d ON d.id = u.department_id WHERE u.id = ?",
        (user_id,),
    ).fetchone()


def get_user_by_login(con: sqlite3.Connection, login: str) -> sqlite3.Row | None:
    return con.execute("SELECT * FROM users WHERE login = ?", (login,)).fetchone()


def open_shift_for_user(con: sqlite3.Connection, user_id: int) -> sqlite3.Row | None:
    return con.execute(
        "SELECT * FROM shifts WHERE user_id = ? AND ended_at IS NULL", (user_id,)
    ).fetchone()


def get_shift(con: sqlite3.Connection, shift_id: int) -> sqlite3.Row | None:
    return con.execute("SELECT * FROM shifts WHERE id = ?", (shift_id,)).fetchone()


def list_breaks(con: sqlite3.Connection, shift_id: int) -> list[sqlite3.Row]:
    return con.execute(
        "SELECT * FROM breaks WHERE shift_id = ? ORDER BY started_at, id", (shift_id,)
    ).fetchall()


def active_break(con: sqlite3.Connection, shift_id: int) -> sqlite3.Row | None:
    return con.execute(
        "SELECT * FROM breaks WHERE shift_id = ? AND ended_at IS NULL ORDER BY id DESC LIMIT 1",
        (shift_id,),
    ).fetchone()


def shifts_for_user_between(
    con: sqlite3.Connection, user_id: int, date_from: str, date_to: str, limit: int = 500
) -> list[sqlite3.Row]:
    return con.execute(
        """SELECT * FROM shifts
           WHERE user_id = ? AND work_date BETWEEN ? AND ?
           ORDER BY work_date DESC, started_at DESC LIMIT ?""",
        (user_id, date_from, date_to, limit),
    ).fetchall()


def shifts_for_department_between(
    con: sqlite3.Connection, department_id: int, date_from: str, date_to: str
) -> list[sqlite3.Row]:
    return con.execute(
        """SELECT s.*, u.full_name, u.position
           FROM shifts s JOIN users u ON u.id = s.user_id
           WHERE u.department_id = ? AND s.work_date BETWEEN ? AND ?
           ORDER BY s.work_date, u.full_name, s.started_at""",
        (department_id, date_from, date_to),
    ).fetchall()


def breaks_for_shifts(con: sqlite3.Connection, shift_ids: list[int]) -> dict[int, list[sqlite3.Row]]:
    if not shift_ids:
        return {}
    placeholders = ",".join("?" for _ in shift_ids)
    rows = con.execute(
        f"SELECT * FROM breaks WHERE shift_id IN ({placeholders}) ORDER BY started_at, id",
        tuple(shift_ids),
    ).fetchall()
    result: dict[int, list[sqlite3.Row]] = {}
    for row in rows:
        result.setdefault(row["shift_id"], []).append(row)
    return result


def audit_entries(
    con: sqlite3.Connection, department_id: int | None = None, limit: int = 100
) -> list[sqlite3.Row]:
    sql = """SELECT a.*, u.full_name AS actor_name, u.department_id AS actor_department
             FROM audit_log a LEFT JOIN users u ON u.id = a.actor_id"""
    params: list = []
    if department_id is not None:
        sql += " WHERE u.department_id = ?"
        params.append(department_id)
    sql += " ORDER BY a.id DESC LIMIT ?"
    params.append(limit)
    return con.execute(sql, tuple(params)).fetchall()
