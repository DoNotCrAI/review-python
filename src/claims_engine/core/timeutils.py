"""Time helpers. Database timestamps are aware UTC; business dates use the policy time zone."""
from __future__ import annotations

from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def local_date(ts: datetime, tz_name: str) -> date:
    """Calendar date of an aware timestamp in the given IANA time zone."""
    if ts.tzinfo is None:
        raise ValueError("naive datetime passed to local_date")
    return ts.astimezone(ZoneInfo(tz_name)).date()


def end_of_local_day(day: date, tz_name: str) -> datetime:
    return datetime.combine(day, time.max, tzinfo=ZoneInfo(tz_name))


def start_of_local_day(day: date, tz_name: str) -> datetime:
    return datetime.combine(day, time.min, tzinfo=ZoneInfo(tz_name))
