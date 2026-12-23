"""Наполнение тестовой базы демонстрационными данными."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, time, timedelta

from . import auth, db
from .timecalc import fmt_dt

DEPARTMENTS = ["Отдел информационных технологий", "Отдел кадров"]

USERS = [
    # full_name, position, login, password, role, department,
    ("Кузнецов Андрей Петрович", "Начальник отдела ИТ", "kuznetsov", "manager123", "manager", 1),
    ("Смирнов Илья Викторович", "Инженер-программист", "smirnov", "employee123", "employee", 1),
    ("Орлова Мария Сергеевна", "Специалист по тестированию", "orlova", "employee123", "employee", 1),
    ("Волкова Елена Николаевна", "Начальник отдела кадров", "volkova", "manager123", "manager", 2),
    ("Новиков Дмитрий Олегович", "Специалист по кадрам", "novikov", "employee123", "employee", 2),
]


def _working_days(today: date, count: int) -> list[date]:
    days: list[date] = []
    cursor = today - timedelta(days=1)
    while len(days) < count:
        if cursor.weekday() < 5:
            days.append(cursor)
        cursor -= timedelta(days=1)
    return list(reversed(days))


def seed(con: sqlite3.Connection, today: date | None = None, demo_shifts: bool = True) -> None:
    """Создаёт отделы, пользователей и демонстрационные смены за прошлые рабочие дни."""
    today = today or date.today()
    for name in DEPARTMENTS:
        con.execute("INSERT OR IGNORE INTO departments (name) VALUES (?)", (name,))
    if con.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        for full_name, position, login, password, role, dep_id in USERS:
            con.execute(
                """INSERT INTO users (full_name, position, login, password_hash, role, department_id, is_active)
                   VALUES (?, ?, ?, ?, ?, ?, 1)""",
                (full_name, position, login, auth.hash_password(password), role, dep_id),
            )
    con.commit()

    if not demo_shifts:
        return
    if con.execute("SELECT COUNT(*) FROM shifts").fetchone()[0] > 0:
        return

    users = {u["login"]: u["id"] for u in db.list_users(con)}
    working_days = _working_days(today, 8)

    schedule = {
        "smirnov": (time(9, 0), time(18, 0), time(12, 0), 45),
        "orlova": (time(9, 15), time(18, 15), time(13, 0), 40),
    }
    for login, (start_t, end_t, lunch_t, lunch_len) in schedule.items():
        user_id = users[login]
        for index, day in enumerate(working_days):
            if index == 2 and login == "smirnov":
                continue  # день без отметки: видно в отчёте как пропуск
            started = datetime.combine(day, start_t) + timedelta(minutes=(index % 3) * 5)
            ended = datetime.combine(day, end_t) + timedelta(minutes=(index % 3) * 5)
            comment = "Плановые задачи" if index % 2 == 0 else ""
            cur = con.execute(
                """INSERT INTO shifts (user_id, work_date, started_at, ended_at, comment, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    user_id,
                    day.isoformat(),
                    fmt_dt(started),
                    fmt_dt(ended),
                    comment,
                    fmt_dt(started),
                    fmt_dt(ended),
                ),
            )
            shift_id = int(cur.lastrowid)
            lunch_start = datetime.combine(day, lunch_t) + timedelta(minutes=(index % 3) * 5)
            lunch_end = lunch_start + timedelta(minutes=lunch_len)
            con.execute(
                "INSERT INTO breaks (shift_id, started_at, ended_at, reason) VALUES (?, ?, ?, ?)",
                (shift_id, fmt_dt(lunch_start), fmt_dt(lunch_end), "Обеденный перерыв"),
            )
            con.execute(
                """INSERT INTO audit_log (at, actor_id, action, entity, entity_id, details)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    fmt_dt(ended),
                    user_id,
                    "shift.close",
                    "shift",
                    shift_id,
                    f'{{"started_at": "{fmt_dt(started)}", "ended_at": "{fmt_dt(ended)}"}}',
                ),
            )
    con.commit()


def main() -> None:  # pragma: no cover
    import argparse

    parser = argparse.ArgumentParser(description="Наполнение БД демо-данными")
    parser.add_argument("--db", default="data/timetrack.db")
    parser.add_argument("--no-shifts", action="store_true")
    args = parser.parse_args()
    db.init_db(args.db)
    con = db.connect(args.db)
    try:
        seed(con, demo_shifts=not args.no_shifts)
    finally:
        con.close()
    print(f"База {args.db} готова")


if __name__ == "__main__":  # pragma: no cover
    main()
