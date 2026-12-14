"""Claim timeline (SPEC 11.5): one chronological view of everything that happened to a claim.

Staff see everything. Policyholders see the customer-facing part: filing, decisions, payments
and non-internal messages.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.audit import AuditEvent
from ..models.claim import Claim
from ..models.message import ClaimMessage
from ..models.payment import Payment
from ..models.reserve import ReserveEntry
from .claim_access import is_staff, visible_claim
from .claim_service import Actor

CUSTOMER_AUDIT_ACTIONS = frozenset({"submitted", "approved", "rejected", "reopened", "paid"})


def _utc(value: datetime) -> datetime:
    """SQLite hands back naive datetimes; everything we store is UTC."""
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


@dataclass(order=True)
class Event:
    at: datetime
    kind: str = field(compare=False)
    summary: str = field(compare=False)
    data: dict[str, Any] = field(compare=False, default_factory=dict)

    def __post_init__(self) -> None:
        self.at = _utc(self.at)


def _incident(claim: Claim) -> Event:
    return Event(datetime.combine(claim.incident_date, time.min), "incident", "Loss occurred")


def _audit_events(session: Session, claim: Claim) -> list[Event]:
    rows = session.scalars(
        select(AuditEvent).where(AuditEvent.entity == "claim", AuditEvent.entity_id == claim.id)
    )
    return [Event(r.created_at, "audit", r.action, {"actor": r.actor, **(r.payload or {})}) for r in rows]


def _messages(session: Session, claim: Claim) -> list[Event]:
    rows = session.scalars(select(ClaimMessage).where(ClaimMessage.claim_id == claim.id))
    return [
        Event(m.created_at, "message", f"Message from {m.author_name}", {"body": m.body, "internal": m.internal})
        for m in rows
    ]


def _payments(session: Session, claim: Claim) -> list[Event]:
    rows = session.scalars(select(Payment).where(Payment.claim_id == claim.id))
    return [
        Event(p.sent_at or p.created_at, "payment", f"Payment {p.status.value}",
              {"amount": str(p.amount), "currency": p.currency})
        for p in rows
    ]


def _reserves(session: Session, claim: Claim) -> list[Event]:
    rows = session.scalars(select(ReserveEntry).where(ReserveEntry.claim_id == claim.id))
    return [
        Event(r.created_at, "reserve", f"{r.kind.value} reserve set to {r.balance_after}", {"reason": r.reason})
        for r in rows
    ]


def timeline(session: Session, actor: Actor, claim_id: int) -> list[Event]:
    claim = visible_claim(session, actor, claim_id)
    events = [_incident(claim), Event(claim.filed_at, "filed", "Claim filed")]
    events += _audit_events(session, claim)
    events += _messages(session, claim)
    events += _payments(session, claim)
    if is_staff(actor):
        events += _reserves(session, claim)
    else:
        events = [e for e in events if e.kind != "audit" or e.summary in CUSTOMER_AUDIT_ACTIONS]
    return sorted(events)
