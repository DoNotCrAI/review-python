"""Daily SEPA credit-transfer batch for EUR payouts (SPEC §35).

EUR payouts are not sent one by one through the payment provider; finance downloads one
pain.001.001.03 file per tenant and business day and uploads it to the bank. Payments created
before the 15:00 Europe/Amsterdam cut-off go into that day's batch.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.timeutils import utcnow
from ..models.claim import Claim, ClaimStatus
from ..models.payment import Payment, PaymentStatus
from ..models.policy import Policy
from ..models.tenant import Tenant
from .state_machine import transition

CUTOFF = time(15, 0)


@dataclass(frozen=True)
class Batch:
    message_id: str
    xml: str
    count: int
    total: Decimal


def cutoff_for(day: date) -> datetime:
    return datetime.combine(day, CUTOFF)


def batch_payments(session: Session, tenant_id: int, day: date) -> list[tuple[Payment, Policy]]:
    stmt = (
        select(Payment, Policy)
        .join(Claim, Claim.id == Payment.claim_id)
        .join(Policy, Policy.id == Claim.policy_id)
        .where(
            Payment.tenant_id == tenant_id,
            Payment.currency == "EUR",
            Payment.status == PaymentStatus.PENDING,
            Payment.created_at <= cutoff_for(day),
        )
        .order_by(Payment.id)
    )
    return [(row[0], row[1]) for row in session.execute(stmt)]


def _transaction(payment: Payment, policy: Policy) -> str:
    return f"""
      <CdtTrfTxInf>
        <PmtId><EndToEndId>{payment.idempotency_key}</EndToEndId></PmtId>
        <Amt><InstdAmt Ccy="EUR">{payment.amount}</InstdAmt></Amt>
        <Cdtr><Nm>{policy.holder_name}</Nm></Cdtr>
        <CdtrAcct><Id><IBAN>{policy.bank_account}</IBAN></Id></CdtrAcct>
        <RmtInf><Ustrd>Claim payment {payment.idempotency_key}</Ustrd></RmtInf>
      </CdtTrfTxInf>"""


def build_batch(tenant: Tenant, debtor_iban: str, day: date, rows: list[tuple[Payment, Policy]]) -> Batch:
    message_id = f"{tenant.slug.upper()}-{day:%Y%m%d}"
    total = sum(float(p.amount) for p, _ in rows)
    transactions = "".join(_transaction(p, pol) for p, pol in rows)
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.03">
  <CstmrCdtTrfInitn>
    <GrpHdr>
      <MsgId>{message_id}</MsgId>
      <CreDtTm>{utcnow():%Y-%m-%dT%H:%M:%S}</CreDtTm>
      <NbOfTxs>{len(rows)}</NbOfTxs>
      <CtrlSum>{total:.2f}</CtrlSum>
      <InitgPty><Nm>{tenant.name}</Nm></InitgPty>
    </GrpHdr>
    <PmtInf>
      <PmtInfId>{message_id}-1</PmtInfId>
      <PmtMtd>TRF</PmtMtd>
      <ReqdExctnDt>{day.isoformat()}</ReqdExctnDt>
      <Dbtr><Nm>{tenant.name}</Nm></Dbtr>
      <DbtrAcct><Id><IBAN>{debtor_iban}</IBAN></Id></DbtrAcct>{transactions}
    </PmtInf>
  </CstmrCdtTrfInitn>
</Document>
"""
    return Batch(message_id=message_id, xml=xml, count=len(rows), total=Decimal(f"{total:.2f}"))


def export_batch(session: Session, tenant_id: int, debtor_iban: str, day: date) -> Batch:
    tenant = session.get(Tenant, tenant_id)
    rows = batch_payments(session, tenant_id, day)
    batch = build_batch(tenant, debtor_iban, day, rows)
    now = utcnow()
    for payment, _ in rows:
        payment.status = PaymentStatus.SENT
        payment.sent_at = now
        payment.provider_reference = batch.message_id
        claim = session.get(Claim, payment.claim_id)
        if claim is not None and claim.status is ClaimStatus.APPROVED:
            transition(claim, ClaimStatus.PAID)
    session.commit()
    return batch
