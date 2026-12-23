from datetime import datetime

import pytest

from timetrack.timecalc import (
    InvalidTime,
    break_minutes,
    duration_minutes,
    minutes_to_hhmm,
    minutes_to_hours,
    net_minutes,
    parse_date,
    parse_dt,
)


def test_parse_dt_accepts_two_formats():
    assert parse_dt("2025-03-12 09:00") == datetime(2025, 3, 12, 9, 0)
    assert parse_dt("2025-03-12 09:00:30") == datetime(2025, 3, 12, 9, 0, 30)


def test_parse_dt_rejects_garbage():
    with pytest.raises(InvalidTime):
        parse_dt("12.03.2025 9")


def test_parse_date_rejects_wrong_format():
    with pytest.raises(InvalidTime):
        parse_date("2025/03/12")


def test_duration_minutes_positive():
    assert duration_minutes(datetime(2025, 3, 12, 9, 0), datetime(2025, 3, 12, 17, 30)) == 510


def test_duration_minutes_negative_raises():
    with pytest.raises(InvalidTime):
        duration_minutes(datetime(2025, 3, 12, 18, 0), datetime(2025, 3, 12, 9, 0))


def test_net_minutes_subtracts_breaks():
    start, end = datetime(2025, 3, 12, 9, 0), datetime(2025, 3, 12, 18, 0)
    breaks = [(datetime(2025, 3, 12, 13, 0), datetime(2025, 3, 12, 13, 45))]
    assert net_minutes(start, end, breaks) == 495


def test_net_minutes_never_negative():
    start, end = datetime(2025, 3, 12, 9, 0), datetime(2025, 3, 12, 10, 0)
    breaks = [(datetime(2025, 3, 12, 9, 0), datetime(2025, 3, 12, 11, 0))]
    assert net_minutes(start, end, breaks) == 0


def test_open_break_counts_up_to_now():
    start, end = datetime(2025, 3, 12, 9, 0), datetime(2025, 3, 12, 12, 0)
    breaks = [(datetime(2025, 3, 12, 11, 0), None)]
    assert net_minutes(start, end, breaks, now=end) == 120


def test_break_outside_shift_raises():
    with pytest.raises(InvalidTime):
        break_minutes(
            [(datetime(2025, 3, 12, 8, 0), datetime(2025, 3, 12, 8, 30))],
            now=datetime(2025, 3, 12, 18, 0),
            shift_start=datetime(2025, 3, 12, 9, 0),
            shift_end=datetime(2025, 3, 12, 18, 0),
        )


def test_minutes_to_hhmm():
    assert minutes_to_hhmm(0) == "0:00"
    assert minutes_to_hhmm(435) == "7:15"
    assert minutes_to_hhmm(-5) == "0:00"


def test_minutes_to_hours_rounding():
    assert minutes_to_hours(435) == 7.25
    assert minutes_to_hours(100) == 1.67
