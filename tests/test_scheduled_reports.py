from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from claims_engine.core.errors import Conflict
from claims_engine.models.report_schedule import ReportSchedule
from claims_engine.services import scheduled_reports


def test_is_due() -> None:
    schedule = ReportSchedule(weekday=0, hour=8)
    assert scheduled_reports.is_due(schedule, datetime(2026, 2, 9, 8, 15, tzinfo=timezone.utc))
    assert not scheduled_reports.is_due(schedule, datetime(2026, 2, 9, 9, 0, tzinfo=timezone.utc))


def test_week_window() -> None:
    assert scheduled_reports.week_window(date(2026, 2, 9)) == (date(2026, 2, 2), date(2026, 2, 9))


def test_csv() -> None:
    out = scheduled_reports.to_csv([{"a": 1, "b": "x"}, {"a": 2, "b": "y"}])
    assert out.splitlines() == ["a,b", "1,x", "2,y"]


def test_unknown_report(session, tenant) -> None:
    with pytest.raises(Conflict):
        scheduled_reports.create_schedule(session, tenant.id, "salaries", ["a@example.com"], 0, 8, "user:1")


def test_run_due_sends(session, tenant, monkeypatch) -> None:
    sent = []
    monkeypatch.setattr(scheduled_reports, "send_email", lambda **kw: sent.append(kw["to"]))
    scheduled_reports.create_schedule(session, tenant.id, "open_claims", ["ops@example.com"], 0, 8, "user:1")
    assert scheduled_reports.run_due(session, datetime(2026, 2, 9, 8, 5, tzinfo=timezone.utc)) == 1
    assert sent == ["ops@example.com"]
