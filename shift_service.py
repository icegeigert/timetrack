"""Доменные сервисы учёта смен: открытие, перерывы, закрытие, корректировка."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime

from . import db
from .timecalc import (
    ActiveBreakExists,
    Forbidden,
    InvalidTime,
    NoActiveBreak,
    NoOpenShift,
    NotFound,
    ShiftAlreadyOpen,
    break_minutes,
    duration_minutes,
    fmt_dt,
    net_minutes,
    parse_dt,
)


def _now(now: datetime | None) -> datetime:
    return (now or datetime.now()).replace(microsecond=0)


def _write_audit(
    con: sqlite3.Connection,
    actor_id: int,
    action: str,
    entity: str,
    entity_id: int,
    at: datetime,
    details: dict | None = None,
) -> None:
    con.execute(
        "INSERT INTO audit_log (at, actor_id, action, entity, entity_id, details) VALUES (?, ?, ?, ?, ?, ?)",
        (fmt_dt(at), actor_id, action, entity, entity_id, json.dumps(details or {}, ensure_ascii=False)),
    )


def open_shift(
    con: sqlite3.Connection, user_id: int, now: datetime | None = None, comment: str = ""
) -> sqlite3.Row:
    """Открывает смену. Повторная отметка при открытой смене блокируется."""
    moment = _now(now)
    if db.open_shift_for_user(con, user_id) is not None:
        raise ShiftAlreadyOpen("Смена уже открыта: сначала завершите текущую смену")
    cur = con.execute(
        """INSERT INTO shifts (user_id, work_date, started_at, ended_at, comment, created_at, updated_at)
           VALUES (?, ?, ?, NULL, ?, ?, ?)""",
        (
            user_id,
            moment.strftime("%Y-%m-%d"),
            fmt_dt(moment),
            (comment or "").strip()[:500],
            fmt_dt(moment),
            fmt_dt(moment),
        ),
    )
    shift_id = int(cur.lastrowid)
    _write_audit(con, user_id, "shift.open", "shift", shift_id, moment, {"started_at": fmt_dt(moment)})
    con.commit()
    return db.get_shift(con, shift_id)


def start_break(
    con: sqlite3.Connection,
    user_id: int,
    now: datetime | None = None,
    reason: str = "",
) -> sqlite3.Row:
    """Начинает перерыв внутри открытой смены."""
    moment = _now(now)
    shift = db.open_shift_for_user(con, user_id)
    if shift is None:
        raise NoOpenShift("Нет открытой смены: перерыв невозможен")
    if parse_dt(shift["started_at"]) > moment:
        raise InvalidTime("Перерыв не может начинаться раньше смены")
    if db.active_break(con, shift["id"]) is not None:
        raise ActiveBreakExists("Перерыв уже идёт: завершите текущий перерыв")
    cur = con.execute(
        "INSERT INTO breaks (shift_id, started_at, ended_at, reason) VALUES (?, ?, NULL, ?)",
        (shift["id"], fmt_dt(moment), (reason or "").strip()[:200]),
    )
    con.execute("UPDATE shifts SET updated_at = ? WHERE id = ?", (fmt_dt(moment), shift["id"]))
    _write_audit(con, user_id, "break.start", "break", int(cur.lastrowid), moment, {"shift_id": shift["id"]})
    con.commit()
    return con.execute("SELECT * FROM breaks WHERE id = ?", (cur.lastrowid,)).fetchone()


def end_break(con: sqlite3.Connection, user_id: int, now: datetime | None = None) -> sqlite3.Row:
    """Завершает активный перерыв."""
    moment = _now(now)
    shift = db.open_shift_for_user(con, user_id)
    if shift is None:
        raise NoOpenShift("Нет открытой смены")
    brk = db.active_break(con, shift["id"])
    if brk is None:
        raise NoActiveBreak("Активного перерыва нет")
    if moment < parse_dt(brk["started_at"]):
        raise InvalidTime("Окончание перерыва раньше его начала")
    con.execute("UPDATE breaks SET ended_at = ? WHERE id = ?", (fmt_dt(moment), brk["id"]))
    con.execute("UPDATE shifts SET updated_at = ? WHERE id = ?", (fmt_dt(moment), shift["id"]))
    _write_audit(con, user_id, "break.end", "break", brk["id"], moment, {"shift_id": shift["id"]})
    con.commit()
    return con.execute("SELECT * FROM breaks WHERE id = ?", (brk["id"],)).fetchone()


def close_shift(
    con: sqlite3.Connection, user_id: int, now: datetime | None = None, comment: str | None = None
) -> sqlite3.Row:
    """Закрывает открытую смену. Незакрытый перерыв нужно завершить заранее."""
    moment = _now(now)
    shift = db.open_shift_for_user(con, user_id)
    if shift is None:
        raise NoOpenShift("Нет открытой смены")
    if db.active_break(con, shift["id"]) is not None:
        raise ActiveBreakExists("Сначала завершите перерыв, затем закройте смену")
    start = parse_dt(shift["started_at"])
    if moment <= start:
        raise InvalidTime("Время окончания должно быть позже времени начала")
    new_comment = shift["comment"] if comment is None else comment.strip()[:500]
    con.execute(
        "UPDATE shifts SET ended_at = ?, comment = ?, updated_at = ? WHERE id = ?",
        (fmt_dt(moment), new_comment, fmt_dt(moment), shift["id"]),
    )
    _write_audit(
        con, user_id, "shift.close", "shift", shift["id"], moment,
        {"started_at": shift["started_at"], "ended_at": fmt_dt(moment)},
    )
    con.commit()
    return db.get_shift(con, shift["id"])


def correct_shift(
    con: sqlite3.Connection,
    actor: sqlite3.Row,
    shift_id: int,
    started_at: str | datetime,
    ended_at: str | datetime,
    comment: str | None = None,
    now: datetime | None = None,
) -> sqlite3.Row:
    """Корректировка смены руководителем своего отдела с записью в журнал изменений."""
    if actor["role"] != "manager":
        raise Forbidden("Корректировка доступна только руководителю")
    shift = db.get_shift(con, shift_id)
    if shift is None:
        raise NotFound("Смена не найдена")
    owner = db.get_user(con, shift["user_id"])
    if owner is None or owner["department_id"] != actor["department_id"]:
        raise Forbidden("Смена относится к другому отделу")
    start = parse_dt(started_at)
    end = parse_dt(ended_at)
    if end <= start:
        raise InvalidTime("Время окончания должно быть позже времени начала")
    breaks = db.list_breaks(con, shift_id)
    break_pairs = [(parse_dt(b["started_at"]), parse_dt(b["ended_at"]) if b["ended_at"] else None) for b in breaks]
    if any(b_end is None for _, b_end in break_pairs):
        raise InvalidTime("В смене есть незакрытый перерыв")
    break_minutes(break_pairs, now or end, start, end)
    moment = _now(now)
    new_comment = shift["comment"] if comment is None else comment.strip()[:500]
    con.execute(
        "UPDATE shifts SET started_at = ?, ended_at = ?, work_date = ?, comment = ?, updated_at = ? WHERE id = ?",
        (fmt_dt(start), fmt_dt(end), start.strftime("%Y-%m-%d"), new_comment, fmt_dt(moment), shift_id),
    )
    _write_audit(
        con, actor["id"], "shift.correct", "shift", shift_id, moment,
        {
            "before": {"started_at": shift["started_at"], "ended_at": shift["ended_at"], "comment": shift["comment"]},
            "after": {"started_at": fmt_dt(start), "ended_at": fmt_dt(end), "comment": new_comment},
        },
    )
    con.commit()
    return db.get_shift(con, shift_id)


def shift_summary(con: sqlite3.Connection, shift: sqlite3.Row, now: datetime | None = None) -> dict:
    """Сводка по смене: статус, перерывы, отработанные минуты."""
    moment = _now(now)
    breaks = db.list_breaks(con, shift["id"])
    start = parse_dt(shift["started_at"])
    ended = parse_dt(shift["ended_at"]) if shift["ended_at"] else None
    pairs = [(parse_dt(b["started_at"]), parse_dt(b["ended_at"]) if b["ended_at"] else None) for b in breaks]
    on_break = any(b_end is None for _, b_end in pairs)
    end_for_calc = ended or moment
    worked = net_minutes(start, end_for_calc, pairs, now=end_for_calc)
    breaks_view = []
    for brk in breaks:
        b_start = parse_dt(brk["started_at"])
        b_end = parse_dt(brk["ended_at"]) if brk["ended_at"] else None
        breaks_view.append(
            {
                "id": brk["id"],
                "started_at": b_start,
                "ended_at": b_end,
                "minutes": duration_minutes(b_start, b_end or end_for_calc),
                "reason": brk["reason"],
            }
        )
    return {
        "shift": shift,
        "started_at": start,
        "ended_at": ended,
        "is_open": ended is None,
        "on_break": on_break,
        "breaks": breaks,
        "breaks_view": breaks_view,
        "break_minutes": break_minutes(pairs, end_for_calc, start, ended),
        "gross_minutes": duration_minutes(start, end_for_calc),
        "worked_minutes": worked,
    }


def today_status(con: sqlite3.Connection, user_id: int, now: datetime | None = None) -> dict:
    """Текущее состояние сотрудника: открытая смена, активный перерыв, смены за сегодня."""
    moment = _now(now)
    open_shift = db.open_shift_for_user(con, user_id)
    today = moment.strftime("%Y-%m-%d")
    today_shifts = [
        shift_summary(con, s, moment)
        for s in db.shifts_for_user_between(con, user_id, today, today)
        if s["ended_at"] is not None
    ]
    active_break_row = db.active_break(con, open_shift["id"]) if open_shift is not None else None
    return {
        "open_shift": open_shift,
        "active_break": active_break_row,
        "today_closed": today_shifts,
        "summary": shift_summary(con, open_shift, moment) if open_shift is not None else None,
    }
