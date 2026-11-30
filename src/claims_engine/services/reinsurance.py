"""Reinsurance cessions (SPEC §21).

Every paid claim payment is ceded to the treaties in force on the payment date. Quota share
cedes a fixed share of each payment; excess of loss cedes the part of the claim above the
retention, up to the layer limit. A ceded amount becomes an expected REINSURANCE recovery.
"""
from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.logging import get_logger
from ..core.money import ZERO, percent_of, quantize_money
from ..models.payment import Payment, PaymentStatus
from ..models.reinsurance import Cession, Treaty, TreatyKind
from ..models.reserve import Recovery, RecoveryKind

logger = get_logger(__name__)


def treaties_in_force(session: Session, tenant_id: int, on: object) -> Sequence[Treaty]:
    stmt = select(Treaty).where(
        Treaty.tenant_id == tenant_id,
        Treaty.active.is_(True),
        Treaty.period_start <= on,
        Treaty.period_end >= on,
    )
    return session.scalars(stmt).all()


def ceded_for(treaty: Treaty, payment: Payment) -> Decimal:
    if treaty.kind is TreatyKind.QUOTA_SHARE:
        return percent_of(payment.amount, treaty.cession_pct or ZERO)
    retention = treaty.retention or ZERO
    excess = payment.amount - retention
    return quantize_money(excess) if excess > ZERO else ZERO


def uncededed_payments(session: Session, tenant_id: int) -> Sequence[Payment]:
    ceded_ids = select(Cession.payment_id)
    stmt = select(Payment).where(
        Payment.tenant_id == tenant_id,
        Payment.status.in_([PaymentStatus.SENT, PaymentStatus.CONFIRMED]),
        Payment.id.not_in(ceded_ids),
    )
    return session.scalars(stmt).all()


def cede_payment(session: Session, payment: Payment) -> list[Cession]:
    paid_on = payment.sent_at.date() if payment.sent_at else payment.created_at.date()
    cessions = []
    for treaty in treaties_in_force(session, payment.tenant_id, paid_on):
        amount = ceded_for(treaty, payment)
        if amount <= ZERO:
            continue
        recovery = Recovery(
            tenant_id=payment.tenant_id,
            claim_id=payment.claim_id,
            kind=RecoveryKind.REINSURANCE,
            counterparty=treaty.reinsurer,
            currency=treaty.currency,
            expected_amount=amount,
            notes=f"treaty {treaty.name}, payment {payment.id}",
        )
        session.add(recovery)
        session.flush()
        cession = Cession(
            tenant_id=payment.tenant_id,
            treaty_id=treaty.id,
            claim_id=payment.claim_id,
            payment_id=payment.id,
            ceded_amount=amount,
            currency=treaty.currency,
            recovery_id=recovery.id,
        )
        session.add(cession)
        cessions.append(cession)
    return cessions


def cede_new_payments(session: Session, tenant_id: int) -> int:
    count = 0
    for payment in uncededed_payments(session, tenant_id):
        count += len(cede_payment(session, payment))
        session.commit()
    logger.info("cessions_created", extra={"tenant_id": tenant_id, "cessions": count})
    return count
