from datetime import date, datetime

import pytest

from timetrack import db, report_service, shift_service
from timetrack.timecalc import InvalidTime

NOW = datetime(2025, 3, 12, 10, 0, 0)


def uid(con, login):
    return db.get_user_by_login(con, login)["id"]


def seed_shifts(con):
    s = uid(con, "smirnov")
    o = uid(con, "orlova")
    n = uid(con, "novikov")

    # Смирнов, 10 марта: 9:00–18:00, обед 45 минут → 495 минут
    shift_service.open_shift(con, s, datetime(2025, 3, 10, 9, 0))
    shift_service.start_break(con, s, datetime(2025, 3, 10, 13, 0))
    shift_service.end_break(con, s, datetime(2025, 3, 10, 13, 45))
    shift_service.close_shift(con, s, datetime(2025, 3, 10, 18, 0), "Плановые задачи")

    # Орлова, 10 марта: 9:00–17:00, перерыв 30 минут → 450 минут
    shift_service.open_shift(con, o, datetime(2025, 3, 10, 9, 0))
    shift_service.start_break(con, o, datetime(2025, 3, 10, 12, 0))
    shift_service.end_break(con, o, datetime(2025, 3, 10, 12, 30))
    shift_service.close_shift(con, o, datetime(2025, 3, 10, 17, 0))

    # Смирнов, 11 марта: две смены 9:00–12:00 и 13:00–17:00 → 180 + 240 = 420 минут
    shift_service.open_shift(con, s, datetime(2025, 3, 11, 9, 0))
    shift_service.close_shift(con, s, datetime(2025, 3, 11, 12, 0))
    shift_service.open_shift(con, s, datetime(2025, 3, 11, 13, 0))
    shift_service.close_shift(con, s, datetime(2025, 3, 11, 17, 0))

    # Орлова, 12 марта: открытая смена с 9:00, перерыв 9:30–9:45 → 45 минут на 10:00
    shift_service.open_shift(con, o, datetime(2025, 3, 12, 9, 0))
    shift_service.start_break(con, o, datetime(2025, 3, 12, 9, 30))
    shift_service.end_break(con, o, datetime(2025, 3, 12, 9, 45))

    # Новиков из другого отдела: в отчёт отдела ИТ попасть не должен
    shift_service.open_shift(con, n, datetime(2025, 3, 10, 8, 0))
    shift_service.close_shift(con, n, datetime(2025, 3, 10, 16, 0))
    return {"smirnov_10": None}


def by_key(report):
    return {(r.employee, r.work_date): r for r in report.rows}


def test_parse_period_reversed():
    with pytest.raises(InvalidTime):
        report_service.parse_period("2025-03-12", "2025-03-10")


def test_parse_period_too_long():
    with pytest.raises(InvalidTime):
        report_service.parse_period("2024-01-01", "2025-03-10")


def test_default_period_starts_at_first_day():
    assert report_service.default_period(date(2025, 3, 17)) == ("2025-03-01", "2025-03-17")


def test_report_groups_by_employee_and_day(con):
    seed_shifts(con)
    report = report_service.build_report(con, date(2025, 3, 10), date(2025, 3, 12), 1, NOW)
    rows = by_key(report)

    assert len(report.rows) == 4
    assert rows[("Смирнов Илья Викторович", "2025-03-10")].worked_minutes == 495
    assert rows[("Смирнов Илья Викторович", "2025-03-10")].first_in == "09:00"
    assert rows[("Смирнов Илья Викторович", "2025-03-10")].last_out == "18:00"
    assert rows[("Смирнов Илья Викторович", "2025-03-10")].comment == "Плановые задачи"

    two_shifts = rows[("Смирнов Илья Викторович", "2025-03-11")]
    assert two_shifts.worked_minutes == 420
    assert two_shifts.first_in == "09:00" and two_shifts.last_out == "17:00"
    assert len(two_shifts.shift_ids) == 2

    assert rows[("Орлова Мария Сергеевна", "2025-03-10")].worked_minutes == 450
    assert rows[("Орлова Мария Сергеевна", "2025-03-10")].break_minutes == 30


def test_report_open_shift_counted_to_now(con):
    seed_shifts(con)
    report = report_service.build_report(con, date(2025, 3, 12), date(2025, 3, 12), 1, NOW)
    assert report.has_open_shifts is True
    row = report.rows[0]
    assert row.worked_minutes == 45
    assert row.last_out == "смена открыта"


def test_report_totals(con):
    seed_shifts(con)
    report = report_service.build_report(con, date(2025, 3, 10), date(2025, 3, 12), 1, NOW)
    assert report.total_minutes == 1410
    assert report.total_hhmm == "23:30"
    assert report.total_hours == 23.5
    assert report.days == 3
    assert report.employees == ["Орлова Мария Сергеевна", "Смирнов Илья Викторович"]
    assert report.total_break_minutes == 90


def test_report_isolates_departments(con):
    seed_shifts(con)
    report = report_service.build_report(con, date(2025, 3, 10), date(2025, 3, 12), 1, NOW)
    assert all("Новиков" not in row.employee for row in report.rows)

    other = report_service.build_report(con, date(2025, 3, 10), date(2025, 3, 12), 2, NOW)
    assert [r.employee for r in other.rows] == ["Новиков Дмитрий Олегович"]
    assert other.total_minutes == 480


def test_report_empty_period(con):
    report = report_service.build_report(con, date(2025, 1, 1), date(2025, 1, 31), 1, NOW)
    assert report.rows == []
    assert report.total_minutes == 0
    assert report.days == 0


def test_report_reversed_period(con):
    with pytest.raises(InvalidTime):
        report_service.build_report(con, date(2025, 3, 12), date(2025, 3, 10), 1, NOW)


def test_csv_export(con):
    seed_shifts(con)
    report = report_service.build_report(con, date(2025, 3, 10), date(2025, 3, 12), 1, NOW)
    text = report_service.report_to_csv(report)
    lines = text.splitlines()
    assert lines[0].split(";") == report_service.CSV_HEADER
    assert len(lines) == 1 + 4 + 2  # шапка, 4 строки, пустая строка, итог
    assert "ИТОГО" in lines[-1]
    assert "23,50" in lines[-1]
    assert "Орлова Мария Сергеевна;Специалист по тестированию;2025-03-10;09:00;17:00;30;7,50" in text


def test_csv_filename():
    assert report_service.csv_filename(date(2025, 3, 10), date(2025, 3, 12)) == (
        "hours_report_2025-03-10_2025-03-12.csv"
    )
