"""Provider invoices: submission by providers, review by adjusters, payment by finance."""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy.orm import Session

from ..core.currency import convert
from ..core.errors import Conflict, Forbidden, LimitExceeded, NotFound
from ..core.logging import get_logger
from ..core.timeutils import utcnow
from ..integrations.payment_provider import default_client
from ..models.invoice import InvoiceLine, InvoiceStatus, ProviderInvoice
from ..models.payment import Payment, PaymentStatus
from ..models.provider import Provider
from ..repositories.claims import ClaimRepository
from ..repositories.invoices import InvoiceRepository
from ..repositories.providers import AssignmentRepository, ProviderRepository
from ..schemas.invoice import InvoiceIn
from . import audit
from .tax import invoice_totals, line_tax

logger = get_logger(__name__)

# Invoices above this gross amount (USD) need a finance approver instead of an adjuster.
FINANCE_REVIEW_THRESHOLD = Decimal("5000.00")


def submit_invoice(session: Session, provider: Provider, data: InvoiceIn) -> ProviderInvoice:
    invoices = InvoiceRepository(session)
    assignment = AssignmentRepository(session).get(data.assignment_id)
    if assignment is None or assignment.provider_id != provider.id:
        raise NotFound(f"assignment {data.assignment_id} not found")

    if invoices.find_by_number(data.invoice_number) is not None:
        raise Conflict(f"invoice {data.invoice_number} was already submitted")

    taxes = [line_tax(l.quantity, l.unit_price, data.country, l.tax_category) for l in data.lines]
    net, tax, gross = invoice_totals(taxes)

    claim = assignment.claim
    if claim.approved_amount and gross > claim.approved_amount:
        raise LimitExceeded(
            f"invoice total {gross} exceeds approved amount {claim.approved_amount} on {claim.claim_number}"
        )

    invoice = ProviderInvoice(
        tenant_id=assignment.tenant_id,
        provider_id=provider.id,
        assignment_id=assignment.id,
        claim_id=claim.id,
        invoice_number=data.invoice_number,
        issue_date=data.issue_date,
        country=data.country,
        currency=data.currency,
        net_total=net,
        tax_total=tax,
        gross_total=gross,
        lines=[
            InvoiceLine(
                description=l.description,
                quantity=l.quantity,
                unit_price=l.unit_price,
                tax_category=l.tax_category,
                net_amount=t.net,
                tax_amount=t.tax,
            )
            for l, t in zip(data.lines, taxes)
        ],
    )
    invoices.add(invoice)
    session.flush()
    audit.record(
        session,
        tenant_id=assignment.tenant_id,
        entity="claim",
        entity_id=claim.id,
        action="provider_invoice_submitted",
        actor=f"provider:{provider.id}",
        payload={"invoice_id": invoice.id, "gross": str(gross), "currency": data.currency},
    )
    session.commit()
    return invoice


def review_invoice(
    session: Session,
    tenant_id: int,
    invoice_id: int,
    *,
    approve: bool,
    reason: str | None,
    reviewer_id: int,
    reviewer_roles: tuple[str, ...],
) -> ProviderInvoice:
    invoice = InvoiceRepository(session).get_for_update(tenant_id, invoice_id)
    if invoice is None:
        raise NotFound(f"invoice {invoice_id} not found")
    if invoice.status is not InvoiceStatus.SUBMITTED:
        raise Conflict(f"invoice {invoice.invoice_number} is {invoice.status.value}")

    gross_usd = convert(invoice.gross_total, invoice.currency, "USD")
    if approve and gross_usd > FINANCE_REVIEW_THRESHOLD and "finance" not in reviewer_roles:
        raise Forbidden("invoices above USD 5,000 need a finance approver")

    invoice.status = InvoiceStatus.APPROVED if approve else InvoiceStatus.REJECTED
    invoice.reviewed_by = reviewer_id
    invoice.reviewed_at = utcnow()
    invoice.rejection_reason = None if approve else (reason or "rejected")
    audit.record(
        session,
        tenant_id=tenant_id,
        entity="claim",
        entity_id=invoice.claim_id,
        action="provider_invoice_approved" if approve else "provider_invoice_rejected",
        actor=f"user:{reviewer_id}",
        payload={"invoice_id": invoice.id, "reason": reason},
    )
    session.commit()
    return invoice


def pay_invoice(session: Session, tenant_id: int, invoice_id: int, actor: str) -> Payment:
    invoice = InvoiceRepository(session).get_for_update(tenant_id, invoice_id)
    if invoice is None:
        raise NotFound(f"invoice {invoice_id} not found")
    if invoice.status is InvoiceStatus.REJECTED:
        raise Conflict(f"invoice {invoice.invoice_number} was rejected")
    if invoice.payment_id is not None:
        raise Conflict(f"invoice {invoice.invoice_number} is already paid")

    provider = ProviderRepository(session).get(invoice.provider_id)
    claim = ClaimRepository(session).get(invoice.claim_id, tenant_id=tenant_id)
    if provider is None or claim is None:
        raise NotFound("provider or claim missing for invoice")

    payment = Payment(
        tenant_id=tenant_id,
        claim_id=claim.id,
        amount=invoice.gross_total,
        currency=invoice.currency,
        status=PaymentStatus.PENDING,
        idempotency_key=f"invoice-{invoice.id}",
    )
    session.add(payment)
    session.flush()

    client = default_client()
    try:
        result = client.send(
            amount=invoice.gross_total,
            currency=invoice.currency,
            account=provider.bank_account,
            reference=payment.idempotency_key,
        )
    finally:
        client.close()

    payment.status = PaymentStatus.SENT
    payment.provider_reference = result.reference
    payment.sent_at = utcnow()
    invoice.status = InvoiceStatus.PAID
    invoice.payment_id = payment.id
    audit.record(
        session,
        tenant_id=tenant_id,
        entity="claim",
        entity_id=claim.id,
        action="provider_invoice_paid",
        actor=actor,
        payload={"invoice_id": invoice.id, "payment_id": payment.id},
    )
    session.commit()
    logger.info("provider_invoice_paid", extra={"invoice_id": invoice.id, "payment_id": payment.id})
    return payment
