"""Расчёт рабочего времени: разбор, форматирование и длительность интервалов."""

from __future__ import annotations

from datetime import datetime

DT_FMT = "%Y-%m-%d %H:%M:%S"
DT_FMT_MINUTE = "%Y-%m-%d %H:%M"
DATE_FMT = "%Y-%m-%d"


class TimeTrackError(Exception):
    """Базовое исключение доменной логики."""

    code = "error"
    http_status = 400


class InvalidTime(TimeTrackError):
    code = "invalid_time"


class ShiftAlreadyOpen(TimeTrackError):
    code = "shift_already_open"
    http_status = 409


class NoOpenShift(TimeTrackError):
    code = "no_open_shift"


class ActiveBreakExists(TimeTrackError):
    code = "active_break_exists"
    http_status = 409


class NoActiveBreak(TimeTrackError):
    code = "no_active_break"


class NotFound(TimeTrackError):
    code = "not_found"
    http_status = 404


class Forbidden(TimeTrackError):
    code = "forbidden"
    http_status = 403


def parse_dt(value: str) -> datetime:
    """Разбирает строку даты-времени в формате '%Y-%m-%d %H:%M' или с секундами."""
    if isinstance(value, datetime):
        return value.replace(microsecond=0)
    text = (value or "").strip()
    for fmt in (DT_FMT, DT_FMT_MINUTE):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    raise InvalidTime(f"Некорректная дата и время: {value!r}")


def parse_date(value: str):
    """Разбирает дату в формате ГГГГ-ММ-ДД."""
    try:
        return datetime.strptime((value or "").strip(), DATE_FMT).date()
    except ValueError as exc:
        raise InvalidTime(f"Некорректная дата: {value!r}") from exc


def fmt_dt(dt: datetime) -> str:
    return dt.strftime(DT_FMT)


def fmt_dt_minute(dt: datetime | str) -> str:
    value = parse_dt(dt) if isinstance(dt, str) else dt
    return value.strftime("%d.%m.%Y %H:%M")


def fmt_time(dt: datetime | str | None) -> str:
    if dt is None:
        return "–"
    value = parse_dt(dt) if isinstance(dt, str) else dt
    return value.strftime("%H:%M")


def duration_minutes(start: datetime, end: datetime) -> int:
    """Длительность интервала в минутах. Отрицательный интервал недопустим."""
    if end < start:
        raise InvalidTime("Время окончания раньше времени начала")
    return int((end - start).total_seconds() // 60)


def break_minutes(
    breaks: list[tuple[datetime, datetime | None]],
    now: datetime,
    shift_start: datetime | None = None,
    shift_end: datetime | None = None,
) -> int:
    """Суммарная длительность перерывов. Незакрытый перерыв считается до now."""
    total = 0
    for b_start, b_end in breaks:
        end = b_end or now
        if end < b_start:
            raise InvalidTime("Окончание перерыва раньше его начала")
        if shift_start is not None and b_start < shift_start:
            raise InvalidTime("Перерыв не может начинаться раньше смены")
        if shift_end is not None and b_start > shift_end:
            raise InvalidTime("Перерыв не может начинаться позже окончания смены")
        # Перерыв, выходящий за границу смены, учитывается только внутри смены.
        effective_end = min(end, shift_end) if shift_end is not None else end
        total += duration_minutes(b_start, effective_end)
    return total


def net_minutes(
    start: datetime,
    end: datetime,
    breaks: list[tuple[datetime, datetime | None]] | None = None,
    now: datetime | None = None,
) -> int:
    """Отработанное время смены с вычетом перерывов, в минутах, не меньше нуля."""
    gross = duration_minutes(start, end)
    moment = now or end
    deducted = break_minutes(breaks or [], moment, start, end)
    return max(gross - deducted, 0)


def minutes_to_hhmm(minutes: int) -> str:
    hours, mins = divmod(max(int(minutes), 0), 60)
    return f"{hours}:{mins:02d}"


def minutes_to_hours(minutes: int) -> float:
    return round(max(int(minutes), 0) / 60.0, 2)
