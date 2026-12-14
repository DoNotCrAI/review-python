from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models.billing import PremiumCollection, PremiumInvoice, PremiumInvoiceStatus
from ..models.policy import Policy, PolicyStatus


class BillingRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, obj: PremiumInvoice | PremiumCollection) -> None:
        self.session.add(obj)

    def invoices_for_policy(self, tenant_id: int, policy_id: int) -> Sequence[PremiumInvoice]:
        stmt = (
            select(PremiumInvoice)
            .where(PremiumInvoice.tenant_id == tenant_id, PremiumInvoice.policy_id == policy_id)
            .order_by(PremiumInvoice.sequence)
        )
        return self.session.scalars(stmt).all()

    def oldest_open_invoice(self, policy_id: int) -> PremiumInvoice | None:
        stmt = (
            select(PremiumInvoice)
            .where(
                PremiumInvoice.policy_id == policy_id,
                PremiumInvoice.status == PremiumInvoiceStatus.OPEN,
            )
            .order_by(PremiumInvoice.due_date)
            .limit(1)
        )
        return self.session.scalars(stmt).first()

    def premium_paid(self, policy_id: int) -> Decimal:
        stmt = select(func.coalesce(func.sum(PremiumInvoice.amount_paid), 0)).where(
            PremiumInvoice.policy_id == policy_id
        )
        return Decimal(self.session.scalar(stmt))

    def overdue_policies(self, as_of: date) -> Sequence[Policy]:
        stmt = (
            select(Policy)
            .join(PremiumInvoice, PremiumInvoice.policy_id == Policy.id)
            .where(
                Policy.status == PolicyStatus.ACTIVE,
                PremiumInvoice.status == PremiumInvoiceStatus.OPEN,
                PremiumInvoice.due_date < as_of,
            )
            .distinct()
        )
        return self.session.scalars(stmt).all()

    def collection_exists(self, provider_event_id: str) -> bool:
        stmt = select(PremiumCollection.id).where(PremiumCollection.provider_event_id == provider_event_id)
        return self.session.scalar(stmt) is not None
