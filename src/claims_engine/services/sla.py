"""Service-level tracking for claims (SPEC §18).

Every claim must receive a first customer-visible staff response within 2 business days of
filing, and a decision within 10 business days. Business hours are 09:00-17:00 Monday to
Friday in the tenant's time zone, excluding the tenant's public holidays.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models.claim import Claim, ClaimStatus
from ..models.message import AuthorKind, ClaimMessage

BUSINESS_START = time(9, 0)
BUSINESS_END = time(17, 0)
HOURS_PER_DAY = 8
FIRST_RESPONSE_DAYS = 2
DECISION_DAYS = 10
OPEN_STATUSES = (ClaimStatus.SUBMITTED, ClaimStatus.UNDER_REVIEW, ClaimStatus.PENDING_SECOND_APPROVAL)


@dataclass(frozen=True)
class SlaStatus:
    claim_id: int
    claim_number: str
    first_response_due: datetime
    first_response_at: datetime | None
    decision_due: datetime
    decided_at: datetime | None

    def breached(self, now: datetime) -> list[str]:
        breaches = []
        if (self.first_response_at or now) > self.first_response_due:
            breaches.append("first_response")
        if (self.decided_at or now) > self.decision_due:
            breaches.append("decision")
        return breaches


def is_business_day(day: date, holidays: Iterable[date]) -> bool:
    return day.weekday() <= 5 and day not in holidays


def add_business_hours(start: datetime, hours: int, tz_name: str, holidays: set[date]) -> datetime:
    """Return the moment ``hours`` business hours after ``start`` (aware, any zone)."""
    tz = ZoneInfo(tz_name)
    moment = start.astimezone(tz)
    remaining = timedelta(hours=hours)

    while remaining > timedelta(0):
        if not is_business_day(moment.date(), holidays) or moment.time() >= BUSINESS_END:
            moment = datetime.combine(moment.date() + timedelta(days=1), BUSINESS_START, tzinfo=tz)
            continue
        if moment.time() < BUSINESS_START:
            moment = datetime.combine(moment.date(), BUSINESS_START, tzinfo=tz)
        end_of_day = datetime.combine(moment.date(), BUSINESS_END, tzinfo=tz)
        available = end_of_day - moment
        step = min(available, remaining)
        moment += step
        remaining -= step
    return moment


def first_staff_response(session: Session, claim_id: int) -> datetime | None:
    stmt = select(func.min(ClaimMessage.created_at)).where(
        ClaimMessage.claim_id == claim_id, ClaimMessage.author_kind == AuthorKind.STAFF
    )
    return session.scalar(stmt)


def sla_for_claim(session: Session, claim: Claim, tz_name: str, holidays: set[date]) -> SlaStatus:
    return SlaStatus(
        claim_id=claim.id,
        claim_number=claim.claim_number,
        first_response_due=add_business_hours(
            claim.filed_at, FIRST_RESPONSE_DAYS * HOURS_PER_DAY, tz_name, holidays
        ),
        first_response_at=first_staff_response(session, claim.id),
        decision_due=add_business_hours(claim.filed_at, DECISION_DAYS * HOURS_PER_DAY, tz_name, holidays),
        decided_at=claim.decided_at,
    )


def open_claims(session: Session, tenant_id: int) -> list[Claim]:
    stmt = select(Claim).where(Claim.tenant_id == tenant_id, Claim.status.in_(OPEN_STATUSES))
    return list(session.scalars(stmt))
