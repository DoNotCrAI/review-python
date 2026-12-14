from __future__ import annotations

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from claims_engine.services.sla import add_business_hours, is_business_day

AMS = "Europe/Amsterdam"


def test_weekday_is_business_day() -> None:
    assert is_business_day(date(2025, 11, 19), set())  # Wednesday


def test_holiday_is_not_business_day() -> None:
    assert not is_business_day(date(2025, 12, 25), {date(2025, 12, 25)})


def test_same_day_hours() -> None:
    start = datetime(2025, 11, 19, 9, 0, tzinfo=ZoneInfo(AMS))
    assert add_business_hours(start, 4, AMS, set()) == datetime(2025, 11, 19, 13, 0, tzinfo=ZoneInfo(AMS))


def test_rolls_to_next_day() -> None:
    start = datetime(2025, 11, 19, 15, 0, tzinfo=ZoneInfo(AMS))
    assert add_business_hours(start, 4, AMS, set()) == datetime(2025, 11, 20, 11, 0, tzinfo=ZoneInfo(AMS))


def test_filed_at_night_starts_next_morning() -> None:
    start = datetime(2025, 11, 19, 22, 0, tzinfo=timezone.utc)  # 23:00 in Amsterdam
    assert add_business_hours(start, 8, AMS, set()) == datetime(2025, 11, 20, 17, 0, tzinfo=ZoneInfo(AMS))


def test_two_business_days() -> None:
    start = datetime(2025, 11, 17, 10, 0, tzinfo=ZoneInfo(AMS))  # Monday
    assert add_business_hours(start, 16, AMS, set()) == datetime(2025, 11, 19, 10, 0, tzinfo=ZoneInfo(AMS))
