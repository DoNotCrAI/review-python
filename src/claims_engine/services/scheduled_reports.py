"""Weekly reports by e-mail (SPEC §38)."""
from __future__ import annotations

import csv
import io
from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import Connection, select, text
from sqlalchemy.orm import Session

from ..core.errors import Conflict
from ..core.logging import get_logger
from ..core.timeutils import utcnow
from ..integrations.email import send_email
from ..models.report_schedule import ReportSchedule
from ..reports.payout_report import build_payout_report

logger = get_logger(__name__)

OPEN_CLAIMS_SQL = text(
    """
    SELECT c.claim_number, c.status, c.currency, c.claimed_amount, c.filed_at,
           p.policy_number, p.holder_name, p.holder_email
    FROM claims c JOIN policies p ON p.id = c.policy_id
    WHERE c.tenant_id = :tenant_id AND c.status IN ('submitted', 'under_review', 'pending_second_approval')
    ORDER BY c.filed_at
    """
)


def _open_claims(conn: Connection, tenant_id: int, start: date, end: date) -> list[dict[str, Any]]:
    return [dict(row._mapping) for row in conn.execute(OPEN_CLAIMS_SQL, {"tenant_id": tenant_id})]


REPORTS: dict[str, Callable[[Connection, int, date, date], list[dict[str, Any]]]] = {
    "payouts": build_payout_report,
    "open_claims": _open_claims,
}


def week_window(today: date) -> tuple[date, date]:
    return today - timedelta(days=7), today


def to_csv(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return ""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def create_schedule(
    session: Session, tenant_id: int, report: str, recipients: list[str], weekday: int, hour: int, actor: str
) -> ReportSchedule:
    if report not in REPORTS:
        raise Conflict(f"unknown report {report}")
    schedule = ReportSchedule(
        tenant_id=tenant_id, report=report, recipients=recipients, weekday=weekday, hour=hour, created_by=actor
    )
    session.add(schedule)
    session.commit()
    return schedule


def is_due(schedule: ReportSchedule, now: datetime) -> bool:
    return now.weekday() == schedule.weekday and now.hour == schedule.hour


def run_due(session: Session, now: datetime | None = None) -> int:
    now = now or utcnow()
    sent = 0
    for schedule in session.scalars(select(ReportSchedule)):
        if not is_due(schedule, now):
            continue
        start, end = week_window(now.date())
        rows = REPORTS[schedule.report](session.connection(), schedule.tenant_id, start, end)
        body = to_csv(rows) or "No data for this period."
        for recipient in schedule.recipients:
            send_email(to=recipient, subject=f"Weekly {schedule.report} report {start} - {end}", body=body)
        schedule.last_sent_at = now
        sent += 1
        logger.info("scheduled_report_sent", schedule_id=schedule.id, recipients=schedule.recipients)
    session.commit()
    return sent
