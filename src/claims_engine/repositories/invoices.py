from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..models.invoice import InvoiceStatus, ProviderInvoice


class InvoiceRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, invoice: ProviderInvoice) -> None:
        self.session.add(invoice)

    def get(self, tenant_id: int, invoice_id: int) -> ProviderInvoice | None:
        stmt = (
            select(ProviderInvoice)
            .where(ProviderInvoice.tenant_id == tenant_id, ProviderInvoice.id == invoice_id)
            .options(selectinload(ProviderInvoice.lines))
        )
        return self.session.scalars(stmt).first()

    def get_for_update(self, tenant_id: int, invoice_id: int) -> ProviderInvoice | None:
        stmt = (
            select(ProviderInvoice)
            .where(ProviderInvoice.tenant_id == tenant_id, ProviderInvoice.id == invoice_id)
            .with_for_update()
        )
        return self.session.scalars(stmt).first()

    def find_by_number(self, invoice_number: str) -> ProviderInvoice | None:
        stmt = select(ProviderInvoice).where(ProviderInvoice.invoice_number == invoice_number)
        return self.session.scalars(stmt).first()

    def for_provider(self, provider_id: int) -> Sequence[ProviderInvoice]:
        stmt = (
            select(ProviderInvoice)
            .where(ProviderInvoice.provider_id == provider_id)
            .options(selectinload(ProviderInvoice.lines))
            .order_by(ProviderInvoice.created_at.desc())
        )
        return self.session.scalars(stmt).all()

    def for_claim(self, tenant_id: int, claim_id: int) -> Sequence[ProviderInvoice]:
        stmt = (
            select(ProviderInvoice)
            .where(ProviderInvoice.tenant_id == tenant_id, ProviderInvoice.claim_id == claim_id)
            .options(selectinload(ProviderInvoice.lines))
        )
        return self.session.scalars(stmt).all()

    def approved_unpaid(self, tenant_id: int) -> Sequence[ProviderInvoice]:
        stmt = select(ProviderInvoice).where(
            ProviderInvoice.tenant_id == tenant_id,
            ProviderInvoice.status == InvoiceStatus.APPROVED,
        )
        return self.session.scalars(stmt).all()
