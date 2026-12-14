"""Premium billing: schedules, collections from the payment provider, dunning, cancellation."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from ..core.errors import Conflict, NotFound
from ..core.logging import get_logger
from ..core.money import ZERO, quantize_money
from ..core.timeutils import utcnow
from ..models.billing import PremiumCollection, PremiumInvoice, PremiumInvoiceStatus
from ..models.policy import Policy, PolicyStatus
from ..repositories.billing import BillingRepository
from ..repositories.policies import PolicyRepository
from . import audit
from .premium_math import cancellation_refund, installment_schedule

logger = get_logger(__name__)

# Days after the due date before an unpaid policy lapses (SPEC 14.4).
GRACE_PERIOD_DAYS = 30


def create_schedule(session: Session, policy: Policy, actor: str) -> list[PremiumInvoice]:
    billing = BillingRepository(session)
    if billing.invoices_for_policy(policy.tenant_id, policy.id):
        raise Conflict(f"policy {policy.policy_number} already has a premium schedule")

    invoices = []
    for item in installment_schedule(
        policy.annual_premium, policy.billing_frequency, policy.coverage_start, policy.coverage_end
    ):
        invoice = PremiumInvoice(
            tenant_id=policy.tenant_id,
            policy_id=policy.id,
            sequence=item.sequence,
            period_start=item.period_start,
            period_end=item.period_end,
            due_date=item.due_date,
            amount=item.amount,
        )
        billing.add(invoice)
        invoices.append(invoice)
    audit.record(
        session,
        tenant_id=policy.tenant_id,
        entity="policy",
        entity_id=policy.id,
        action="premium_schedule_created",
        actor=actor,
        payload={"installments": len(invoices), "annual_premium": str(policy.annual_premium)},
    )
    session.commit()
    return invoices


def apply_collection(
    session: Session,
    *,
    tenant_id: int,
    policy_number: str,
    provider_event_id: str,
    amount: Decimal,
    currency: str,
    received_at: datetime,
) -> PremiumCollection:
    """Allocate money received from a policyholder to open installments, oldest first.

    Anything left over becomes credit on the policy.
    """
    policy = PolicyRepository(session).get_by_number(tenant_id, policy_number)
    if policy is None:
        raise NotFound(f"policy {policy_number} not found")

    billing = BillingRepository(session)
    collection = PremiumCollection(
        tenant_id=tenant_id,
        policy_id=policy.id,
        provider_event_id=provider_event_id,
        amount=amount,
        currency=currency,
        received_at=received_at,
    )
    billing.add(collection)

    remaining = amount
    while remaining > ZERO:
        invoice = billing.oldest_open_invoice(policy.id)
        if invoice is None:
            break
        outstanding = invoice.amount - invoice.amount_paid
        applied = min(outstanding, remaining)
        invoice.amount_paid += applied
        remaining -= applied
        if invoice.amount_paid >= invoice.amount:
            invoice.status = PremiumInvoiceStatus.PAID
            invoice.paid_at = received_at
        session.flush()

    if remaining > ZERO:
        policy.credit_balance += remaining

    if policy.status is PolicyStatus.LAPSED and billing.oldest_open_invoice(policy.id) is None:
        policy.status = PolicyStatus.ACTIVE

    audit.record(
        session,
        tenant_id=tenant_id,
        entity="policy",
        entity_id=policy.id,
        action="premium_collected",
        actor="system:payment-provider",
        payload={"event_id": provider_event_id, "amount": str(amount), "currency": currency},
    )
    session.commit()
    return collection


def run_dunning(session: Session, as_of: date | None = None) -> int:
    """Lapse active policies whose oldest open installment is past the grace period."""
    as_of = as_of or date.today()
    billing = BillingRepository(session)
    lapsed = 0
    for policy in billing.overdue_policies(as_of - timedelta(days=GRACE_PERIOD_DAYS)):
        policy.status = PolicyStatus.LAPSED
        audit.record(
            session,
            tenant_id=policy.tenant_id,
            entity="policy",
            entity_id=policy.id,
            action="policy_lapsed",
            actor="system:dunning",
            payload={"as_of": as_of.isoformat()},
        )
        lapsed += 1
    session.commit()
    logger.info("dunning_finished", extra={"lapsed": lapsed})
    return lapsed


def cancel_policy(
    session: Session, tenant_id: int, policy_id: int, cancel_on: date, *, by_insurer: bool, actor: str
) -> Decimal:
    policy = PolicyRepository(session).get_for_update(tenant_id, policy_id)
    if policy is None:
        raise NotFound(f"policy {policy_id} not found")
    if policy.status is PolicyStatus.CANCELLED:
        raise Conflict(f"policy {policy.policy_number} is already cancelled")

    billing = BillingRepository(session)
    paid = billing.premium_paid(policy.id)
    refund = cancellation_refund(
        policy.annual_premium,
        paid,
        policy.coverage_start,
        policy.coverage_end,
        cancel_on,
        by_insurer=by_insurer,
    )

    for invoice in billing.invoices_for_policy(tenant_id, policy.id):
        if invoice.status is PremiumInvoiceStatus.OPEN:
            invoice.status = PremiumInvoiceStatus.VOID

    policy.status = PolicyStatus.CANCELLED
    policy.cancelled_on = cancel_on
    policy.credit_balance = quantize_money(policy.credit_balance + refund)
    audit.record(
        session,
        tenant_id=tenant_id,
        entity="policy",
        entity_id=policy.id,
        action="policy_cancelled",
        actor=actor,
        payload={"cancel_on": cancel_on.isoformat(), "by_insurer": by_insurer, "refund": str(refund)},
    )
    session.commit()
    return refund


def received_now() -> datetime:
    return utcnow()
