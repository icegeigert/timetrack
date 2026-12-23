import sqlite3
from datetime import datetime, timedelta

import pytest

from timetrack import db, shift_service
from timetrack.timecalc import (
    ActiveBreakExists,
    Forbidden,
    InvalidTime,
    NoActiveBreak,
    NoOpenShift,
    ShiftAlreadyOpen,
)


def user_id(con, login):
    return db.get_user_by_login(con, login)["id"]


def test_open_shift_saves_mark(con):
    uid = user_id(con, "smirnov")
    start = datetime(2025, 3, 12, 9, 0)
    shift = shift_service.open_shift(con, uid, start, "Первая смена")
    assert shift["ended_at"] is None
    assert shift["work_date"] == "2025-03-12"
    assert shift["started_at"] == "2025-03-12 09:00:00"
    assert db.open_shift_for_user(con, uid)["id"] == shift["id"]


def test_reopen_blocked_by_service(con):
    uid = user_id(con, "smirnov")
    shift_service.open_shift(con, uid, datetime(2025, 3, 12, 9, 0))
    with pytest.raises(ShiftAlreadyOpen):
        shift_service.open_shift(con, uid, datetime(2025, 3, 12, 9, 5))
    assert con.execute("SELECT COUNT(*) FROM shifts WHERE user_id = ?", (uid,)).fetchone()[0] == 1


def test_duplicate_open_shift_blocked_by_db_index(con):
    uid = user_id(con, "smirnov")
    now = "2025-03-12 09:00:00"
    con.execute(
        "INSERT INTO shifts (user_id, work_date, started_at, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
        (uid, "2025-03-12", now, now, now),
    )
    con.commit()
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(
            "INSERT INTO shifts (user_id, work_date, started_at, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (uid, "2025-03-13", now, now, now),
        )


def test_reopen_possible_after_close(con):
    uid = user_id(con, "smirnov")
    shift_service.open_shift(con, uid, datetime(2025, 3, 12, 9, 0))
    shift_service.close_shift(con, uid, datetime(2025, 3, 12, 13, 0))
    second = shift_service.open_shift(con, uid, datetime(2025, 3, 12, 14, 0))
    assert second["ended_at"] is None


def test_break_flow_and_deduction(con):
    uid = user_id(con, "smirnov")
    shift_service.open_shift(con, uid, datetime(2025, 3, 12, 9, 0))
    brk = shift_service.start_break(con, uid, datetime(2025, 3, 12, 13, 0), "Обед")
    assert brk["ended_at"] is None
    shift_service.end_break(con, uid, datetime(2025, 3, 12, 13, 45))
    closed = shift_service.close_shift(con, uid, datetime(2025, 3, 12, 18, 0))
    assert closed["ended_at"] == "2025-03-12 18:00:00"
    summary = shift_service.shift_summary(con, closed)
    assert summary["gross_minutes"] == 540
    assert summary["break_minutes"] == 45
    assert summary["worked_minutes"] == 495


def test_break_without_open_shift(con):
    uid = user_id(con, "smirnov")
    with pytest.raises(NoOpenShift):
        shift_service.start_break(con, uid, datetime(2025, 3, 12, 9, 0))
    with pytest.raises(NoOpenShift):
        shift_service.end_break(con, uid, datetime(2025, 3, 12, 9, 0))


def test_double_break_blocked(con):
    uid = user_id(con, "smirnov")
    shift_service.open_shift(con, uid, datetime(2025, 3, 12, 9, 0))
    shift_service.start_break(con, uid, datetime(2025, 3, 12, 12, 0))
    with pytest.raises(ActiveBreakExists):
        shift_service.start_break(con, uid, datetime(2025, 3, 12, 12, 5))


def test_end_break_without_active(con):
    uid = user_id(con, "smirnov")
    shift_service.open_shift(con, uid, datetime(2025, 3, 12, 9, 0))
    with pytest.raises(NoActiveBreak):
        shift_service.end_break(con, uid, datetime(2025, 3, 12, 12, 0))


def test_close_with_active_break_blocked(con):
    uid = user_id(con, "smirnov")
    shift_service.open_shift(con, uid, datetime(2025, 3, 12, 9, 0))
    shift_service.start_break(con, uid, datetime(2025, 3, 12, 13, 0))
    with pytest.raises(ActiveBreakExists):
        shift_service.close_shift(con, uid, datetime(2025, 3, 12, 18, 0))


def test_close_without_open_shift(con):
    uid = user_id(con, "smirnov")
    with pytest.raises(NoOpenShift):
        shift_service.close_shift(con, uid, datetime(2025, 3, 12, 18, 0))


def test_close_before_start_rejected(con):
    uid = user_id(con, "smirnov")
    shift_service.open_shift(con, uid, datetime(2025, 3, 12, 9, 0))
    with pytest.raises(InvalidTime):
        shift_service.close_shift(con, uid, datetime(2025, 3, 12, 8, 59))
    with pytest.raises(InvalidTime):
        shift_service.close_shift(con, uid, datetime(2025, 3, 12, 9, 0))


def test_close_keeps_comment_when_not_passed(con):
    uid = user_id(con, "smirnov")
    shift_service.open_shift(con, uid, datetime(2025, 3, 12, 9, 0), "Планёрка")
    closed = shift_service.close_shift(con, uid, datetime(2025, 3, 12, 18, 0))
    assert closed["comment"] == "Планёрка"


def test_break_earlier_than_shift_rejected(con):
    uid = user_id(con, "smirnov")
    shift_service.open_shift(con, uid, datetime(2025, 3, 12, 9, 0))
    with pytest.raises(InvalidTime):
        shift_service.start_break(con, uid, datetime(2025, 3, 12, 8, 30))


def test_today_status(con):
    uid = user_id(con, "smirnov")
    now = datetime(2025, 3, 12, 9, 0)
    empty = shift_service.today_status(con, uid, now)
    assert empty["open_shift"] is None and empty["summary"] is None

    shift_service.open_shift(con, uid, now)
    running = shift_service.today_status(con, uid, datetime(2025, 3, 12, 10, 30))
    assert running["summary"]["worked_minutes"] == 90
    assert running["active_break"] is None

    shift_service.start_break(con, uid, datetime(2025, 3, 12, 11, 0))
    on_break = shift_service.today_status(con, uid, datetime(2025, 3, 12, 11, 15))
    assert on_break["active_break"] is not None
    assert on_break["summary"]["worked_minutes"] == 120


def test_audit_written_on_actions(con):
    uid = user_id(con, "smirnov")
    shift_service.open_shift(con, uid, datetime(2025, 3, 12, 9, 0))
    shift_service.start_break(con, uid, datetime(2025, 3, 12, 13, 0))
    shift_service.end_break(con, uid, datetime(2025, 3, 12, 13, 30))
    shift_service.close_shift(con, uid, datetime(2025, 3, 12, 18, 0))
    actions = [r["action"] for r in con.execute("SELECT action FROM audit_log ORDER BY id").fetchall()]
    assert actions == ["shift.open", "break.start", "break.end", "shift.close"]


# --- корректировка руководителем -------------------------------------------

def _closed_shift(con):
    uid = user_id(con, "smirnov")
    shift_service.open_shift(con, uid, datetime(2025, 3, 12, 9, 0))
    shift_service.start_break(con, uid, datetime(2025, 3, 12, 13, 0))
    shift_service.end_break(con, uid, datetime(2025, 3, 12, 13, 45))
    return shift_service.close_shift(con, uid, datetime(2025, 3, 12, 18, 0))


def test_correct_shift_by_manager(con):
    manager = db.get_user_by_login(con, "kuznetsov")
    shift = _closed_shift(con)
    updated = shift_service.correct_shift(
        con, manager, shift["id"], "2025-03-12 09:30", "2025-03-12 18:30", "Уточнено",
        now=datetime(2025, 3, 12, 19, 0),
    )
    assert updated["started_at"] == "2025-03-12 09:30:00"
    assert updated["ended_at"] == "2025-03-12 18:30:00"
    assert updated["comment"] == "Уточнено"
    entry = con.execute("SELECT * FROM audit_log WHERE action = 'shift.correct'").fetchone()
    assert entry["actor_id"] == manager["id"]
    assert "09:00" in entry["details"] and "09:30" in entry["details"]


def test_employee_cannot_correct(con):
    employee = db.get_user_by_login(con, "smirnov")
    shift = _closed_shift(con)
    with pytest.raises(Forbidden):
        shift_service.correct_shift(con, employee, shift["id"], "2025-03-12 09:00", "2025-03-12 18:00")


def test_manager_cannot_correct_foreign_department(con):
    foreign_manager = db.get_user_by_login(con, "volkova")
    shift = _closed_shift(con)
    with pytest.raises(Forbidden):
        shift_service.correct_shift(
            con, foreign_manager, shift["id"], "2025-03-12 09:00", "2025-03-12 18:00"
        )


def test_correct_shift_validates_interval(con):
    manager = db.get_user_by_login(con, "kuznetsov")
    shift = _closed_shift(con)
    with pytest.raises(InvalidTime):
        shift_service.correct_shift(con, manager, shift["id"], "2025-03-12 18:00", "2025-03-12 09:00")
    with pytest.raises(InvalidTime):
        shift_service.correct_shift(con, manager, shift["id"], "2025-03-12 09:00", "2025-03-12 09:00")


def test_correct_shift_rejects_break_outside_new_range(con):
    manager = db.get_user_by_login(con, "kuznetsov")
    shift = _closed_shift(con)
    with pytest.raises(InvalidTime):
        shift_service.correct_shift(
            con, manager, shift["id"], "2025-03-12 14:00", "2025-03-12 18:00"
        )


def test_shift_summary_for_open_shift_with_break(con):
    uid = user_id(con, "smirnov")
    start = datetime(2025, 3, 12, 9, 0)
    shift_service.open_shift(con, uid, start)
    shift_service.start_break(con, uid, start + timedelta(hours=3))
    summary = shift_service.shift_summary(con, db.open_shift_for_user(con, uid), start + timedelta(hours=4))
    assert summary["is_open"] is True
    assert summary["on_break"] is True
    assert summary["worked_minutes"] == 180
