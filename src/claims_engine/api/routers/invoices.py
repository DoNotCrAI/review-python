"""Provider invoices: provider portal submission, adjuster review, finance payment."""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from ...core.errors import NotFound
from ...core.partner_auth import get_current_provider
from ...models.provider import Provider
from ...repositories.invoices import InvoiceRepository
from ...schemas.invoice import InvoiceIn, InvoiceOut, InvoiceReview
from ...schemas.payment import PaymentOut
from ...services import invoice_service
from ...services.claim_service import Actor
from ..deps import get_current_actor, get_db, require_role

router = APIRouter(tags=["invoices"])


@router.post(
    "/provider-portal/invoices", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED
)
def submit(
    body: InvoiceIn,
    provider: Provider = Depends(get_current_provider),
    db: Session = Depends(get_db),
) -> InvoiceOut:
    return InvoiceOut.model_validate(invoice_service.submit_invoice(db, provider, body))


@router.get("/provider-portal/invoices", response_model=list[InvoiceOut])
def my_invoices(
    provider: Provider = Depends(get_current_provider),
    db: Session = Depends(get_db),
) -> list[InvoiceOut]:
    return [InvoiceOut.model_validate(i) for i in InvoiceRepository(db).for_provider(provider.id)]


@router.get("/claims/{claim_id}/invoices", response_model=list[InvoiceOut])
def claim_invoices(
    claim_id: int,
    actor: Actor = Depends(require_role("adjuster")),
    db: Session = Depends(get_db),
) -> list[InvoiceOut]:
    return [InvoiceOut.model_validate(i) for i in InvoiceRepository(db).for_claim(actor.tenant_id, claim_id)]


@router.get("/invoices/{invoice_id}", response_model=InvoiceOut)
def get_invoice(
    invoice_id: int,
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> InvoiceOut:
    invoice = InvoiceRepository(db).get(actor.tenant_id, invoice_id)
    if invoice is None:
        raise NotFound(f"invoice {invoice_id} not found")
    return InvoiceOut.model_validate(invoice)


@router.post("/invoices/{invoice_id}/review", response_model=InvoiceOut)
def review(
    invoice_id: int,
    body: InvoiceReview,
    actor: Actor = Depends(require_role("adjuster")),
    db: Session = Depends(get_db),
) -> InvoiceOut:
    invoice = invoice_service.review_invoice(
        db,
        actor.tenant_id,
        invoice_id,
        approve=body.approve,
        reason=body.reason,
        reviewer_id=actor.user_id,
        reviewer_roles=actor.roles,
    )
    return InvoiceOut.model_validate(invoice)


@router.post("/invoices/{invoice_id}/pay", response_model=PaymentOut)
def pay(
    invoice_id: int,
    actor: Actor = Depends(require_role("finance")),
    db: Session = Depends(get_db),
) -> PaymentOut:
    return PaymentOut.model_validate(invoice_service.pay_invoice(db, actor.tenant_id, invoice_id, actor.label))
