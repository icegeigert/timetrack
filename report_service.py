"""Отчёт по отработанным часам за период и экспорт в CSV."""

from __future__ import annotations

import csv
import io
import sqlite3
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from . import db
from .timecalc import (
    InvalidTime,
    break_minutes,
    minutes_to_hhmm,
    minutes_to_hours,
    net_minutes,
    parse_date,
    parse_dt,
)

MAX_RANGE_DAYS = 366


@dataclass
class ReportRow:
    employee: str
    position: str
    work_date: str
    first_in: str
    last_out: str
    break_minutes: int
    worked_minutes: int
    comment: str
    shift_ids: list[int] = field(default_factory=list)

    @property
    def edit_shift_id(self) -> int | None:
        return self.shift_ids[0] if self.shift_ids else None

    @property
    def break_hhmm(self) -> str:
        return minutes_to_hhmm(self.break_minutes)

    @property
    def worked_hhmm(self) -> str:
        return minutes_to_hhmm(self.worked_minutes)

    @property
    def worked_hours(self) -> float:
        return minutes_to_hours(self.worked_minutes)


@dataclass
class Report:
    date_from: date
    date_to: date
    department_id: int | None
    department_name: str
    rows: list[ReportRow] = field(default_factory=list)
    has_open_shifts: bool = False

    @property
    def total_minutes(self) -> int:
        return sum(r.worked_minutes for r in self.rows)

    @property
    def total_break_minutes(self) -> int:
        return sum(r.break_minutes for r in self.rows)

    @property
    def total_hhmm(self) -> str:
        return minutes_to_hhmm(self.total_minutes)

    @property
    def total_hours(self) -> float:
        return minutes_to_hours(self.total_minutes)

    @property
    def employees(self) -> list[str]:
        seen: list[str] = []
        for row in self.rows:
            if row.employee not in seen:
                seen.append(row.employee)
        return seen

    @property
    def days(self) -> int:
        return len({r.work_date for r in self.rows})


def parse_period(date_from: str, date_to: str) -> tuple[date, date]:
    """Разбирает и валидирует границы периода отчёта."""
    start = parse_date(date_from)
    end = parse_date(date_to)
    if end < start:
        raise InvalidTime("Дата окончания периода раньше даты начала")
    if (end - start).days + 1 > MAX_RANGE_DAYS:
        raise InvalidTime(f"Период отчёта не может превышать {MAX_RANGE_DAYS} дней")
    return start, end


def default_period(today: date | None = None) -> tuple[str, str]:
    """Период по умолчанию: с первого числа текущего месяца по сегодня."""
    today = today or date.today()
    return today.replace(day=1).isoformat(), today.isoformat()


def build_report(
    con: sqlite3.Connection,
    date_from: date,
    date_to: date,
    department_id: int,
    now: datetime | None = None,
) -> Report:
    """Строит отчёт по отделу: одна строка на сотрудника и день."""
    if date_to < date_from:
        raise InvalidTime("Дата окончания периода раньше даты начала")
    moment = (now or datetime.now()).replace(microsecond=0)
    department = db.get_department(con, department_id)
    report = Report(
        date_from=date_from,
        date_to=date_to,
        department_id=department_id,
        department_name=department["name"] if department else "",
    )
    shifts = db.shifts_for_department_between(
        con, department_id, date_from.isoformat(), date_to.isoformat()
    )
    breaks_map = db.breaks_for_shifts(con, [s["id"] for s in shifts])

    grouped: dict[tuple[int, str], dict] = {}
    for shift in shifts:
        key = (shift["user_id"], shift["work_date"])
        start = parse_dt(shift["started_at"])
        ended = parse_dt(shift["ended_at"]) if shift["ended_at"] else None
        is_open = ended is None
        end_for_calc = ended or moment
        pairs = [
            (parse_dt(b["started_at"]), parse_dt(b["ended_at"]) if b["ended_at"] else None)
            for b in breaks_map.get(shift["id"], [])
        ]
        worked = net_minutes(start, end_for_calc, pairs, now=end_for_calc)
        deducted = break_minutes(pairs, end_for_calc, start, ended)
        bucket = grouped.setdefault(
            key,
            {
                "employee": shift["full_name"],
                "position": shift["position"],
                "work_date": shift["work_date"],
                "first_in": start,
                "last_out": ended,
                "worked": 0,
                "breaks": 0,
                "comments": [],
                "shift_ids": [],
                "is_open": False,
            },
        )
        if start < bucket["first_in"]:
            bucket["first_in"] = start
        if is_open:
            bucket["is_open"] = True
            report.has_open_shifts = True
        elif bucket["last_out"] is None or ended > bucket["last_out"]:
            bucket["last_out"] = ended
        bucket["shift_ids"].append(shift["id"])
        bucket["worked"] += worked
        bucket["breaks"] += deducted
        if shift["comment"]:
            bucket["comments"].append(shift["comment"].strip())

    for bucket in sorted(grouped.values(), key=lambda b: (b["employee"], b["work_date"])):
        report.rows.append(
            ReportRow(
                employee=bucket["employee"],
                position=bucket["position"],
                work_date=bucket["work_date"],
                first_in=bucket["first_in"].strftime("%H:%M"),
                last_out=bucket["last_out"].strftime("%H:%M") if bucket["last_out"] else "смена открыта",
                break_minutes=bucket["breaks"],
                worked_minutes=bucket["worked"],
                comment="; ".join(bucket["comments"]),
                shift_ids=bucket["shift_ids"],
            )
        )
    return report


CSV_HEADER = [
    "Сотрудник",
    "Должность",
    "Дата",
    "Приход",
    "Уход",
    "Перерывы, мин",
    "Отработано, ч",
    "Комментарий",
]


def report_to_csv(report: Report) -> str:
    """Сериализует отчёт в CSV для Excel: разделитель ';', кодировка UTF-8 с BOM."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerow(CSV_HEADER)
    for row in report.rows:
        writer.writerow(
            [
                row.employee,
                row.position,
                row.work_date,
                row.first_in,
                row.last_out,
                row.break_minutes,
                f"{row.worked_hours:.2f}".replace(".", ","),
                row.comment,
            ]
        )
    writer.writerow([])
    writer.writerow(
        [
            "ИТОГО",
            "",
            f"{report.date_from.isoformat()} – {report.date_to.isoformat()}",
            "",
            "",
            report.total_break_minutes,
            f"{report.total_hours:.2f}".replace(".", ","),
            "",
        ]
    )
    return buffer.getvalue()


def csv_filename(date_from: date, date_to: date) -> str:
    return f"hours_report_{date_from.isoformat()}_{date_to.isoformat()}.csv"


def period_days(date_from: date, date_to: date) -> list[str]:
    """Список дат периода (для подсветки дней без отметок при необходимости)."""
    days = []
    current = date_from
    while current <= date_to:
        days.append(current.isoformat())
        current += timedelta(days=1)
    return days
