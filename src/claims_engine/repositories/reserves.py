from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models.payment import Payment, PaymentStatus
from ..models.reserve import Recovery, RecoveryStatus, ReserveEntry, ReserveKind


class ReserveRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, entry: ReserveEntry) -> None:
        self.session.add(entry)

    def latest(self, claim_id: int, kind: ReserveKind) -> ReserveEntry | None:
        stmt = (
            select(ReserveEntry)
            .where(ReserveEntry.claim_id == claim_id, ReserveEntry.kind == kind)
            .order_by(ReserveEntry.id.desc())
            .limit(1)
        )
        return self.session.scalars(stmt).first()

    def current(self, claim_id: int, kind: ReserveKind) -> Decimal:
        entry = self.latest(claim_id, kind)
        return entry.balance_after if entry else Decimal("0.00")

    def history(self, tenant_id: int, claim_id: int) -> Sequence[ReserveEntry]:
        stmt = (
            select(ReserveEntry)
            .where(ReserveEntry.tenant_id == tenant_id, ReserveEntry.claim_id == claim_id)
            .order_by(ReserveEntry.id)
        )
        return self.session.scalars(stmt).all()

    def claims_with_open_reserves(self, tenant_id: int) -> Sequence[int]:
        latest_ids = (
            select(func.max(ReserveEntry.id))
            .where(ReserveEntry.tenant_id == tenant_id)
            .group_by(ReserveEntry.claim_id, ReserveEntry.kind)
        )
        stmt = (
            select(ReserveEntry.claim_id)
            .where(ReserveEntry.id.in_(latest_ids), ReserveEntry.balance_after > 0)
            .distinct()
        )
        return self.session.scalars(stmt).all()

    def paid_total(self, claim_id: int) -> Decimal:
        stmt = select(func.coalesce(func.sum(Payment.amount), 0)).where(
            Payment.claim_id == claim_id,
            Payment.status.in_([PaymentStatus.SENT, PaymentStatus.CONFIRMED]),
        )
        return Decimal(self.session.scalar(stmt))


class RecoveryRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, recovery: Recovery) -> None:
        self.session.add(recovery)

    def get(self, tenant_id: int, recovery_id: int) -> Recovery | None:
        stmt = select(Recovery).where(Recovery.tenant_id == tenant_id, Recovery.id == recovery_id)
        return self.session.scalars(stmt).first()

    def for_claim(self, tenant_id: int, claim_id: int) -> Sequence[Recovery]:
        stmt = select(Recovery).where(Recovery.tenant_id == tenant_id, Recovery.claim_id == claim_id)
        return self.session.scalars(stmt).all()

    def received_total(self, claim_id: int) -> Decimal:
        stmt = select(func.coalesce(func.sum(Recovery.received_amount), 0)).where(
            Recovery.claim_id == claim_id, Recovery.status == RecoveryStatus.RECEIVED
        )
        return Decimal(self.session.scalar(stmt))
