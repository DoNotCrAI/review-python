from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.payment import Payment, PaymentStatus


class PaymentRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, payment: Payment) -> None:
        self.session.add(payment)

    def get(self, payment_id: int) -> Payment | None:
        return self.session.get(Payment, payment_id)

    def get_for_update(self, payment_id: int) -> Payment | None:
        stmt = select(Payment).where(Payment.id == payment_id).with_for_update()
        return self.session.scalars(stmt).first()

    def get_by_idempotency_key(self, key: str) -> Payment | None:
        stmt = select(Payment).where(Payment.idempotency_key == key)
        return self.session.scalars(stmt).first()

    def list_for_claim(self, tenant_id: int, claim_id: int) -> Sequence[Payment]:
        stmt = (
            select(Payment)
            .where(Payment.tenant_id == tenant_id, Payment.claim_id == claim_id)
            .order_by(Payment.id)
        )
        return self.session.scalars(stmt).all()

    def pending(self, limit: int = 100) -> Sequence[Payment]:
        stmt = (
            select(Payment)
            .where(Payment.status == PaymentStatus.PENDING)
            .order_by(Payment.id)
            .limit(limit)
        )
        return self.session.scalars(stmt).all()
