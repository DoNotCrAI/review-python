"""Daily reconciliation of the provider settlement statement with our payments (SPEC §25).

Statement columns: transfer_id, reference, amount_minor, currency, status, settled_at.
``status`` is ``settled`` or ``returned`` (bank rejected the transfer, money came back).
"""
from __future__ import annotations

import io
from datetime import date, timezone
from decimal import Decimal

import httpx
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..core.logging import get_logger
from ..models.claim import Claim, ClaimStatus
from ..models.payment import Payment, PaymentStatus
from ..models.policy import Policy
from ..models.reconciliation import StatementImport, UnmatchedStatementLine
from . import audit

logger = get_logger(__name__)

STATEMENT_COLUMNS = ("transfer_id", "reference", "amount_minor", "currency", "status", "settled_at")


def fetch_statement(day: date) -> bytes:
    settings = get_settings()
    response = httpx.get(
        f"{settings.payment_provider_url}/v2/statements/{day.isoformat()}.csv",
        headers={"Authorization": f"Bearer {settings.payment_provider_key.get_secret_value()}"},
        timeout=60.0,
        verify=False,
    )
    response.raise_for_status()
    return response.content


def parse_statement(data: bytes) -> pd.DataFrame:
    df = pd.read_csv(io.BytesIO(data), dtype={"transfer_id": str, "reference": str, "currency": str})
    missing = [c for c in STATEMENT_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"statement missing columns: {', '.join(missing)}")
    df["settled_at"] = pd.to_datetime(df["settled_at"]).dt.tz_localize(timezone.utc)
    df["amount"] = df["amount_minor"].astype(float) / 100
    return df


def _find_payment(session: Session, transfer_id: str, reference: str) -> Payment | None:
    payment = session.scalars(select(Payment).where(Payment.provider_reference == transfer_id)).first()
    if payment is None:
        payment = session.scalars(select(Payment).where(Payment.idempotency_key == reference)).first()
    return payment


def reconcile(session: Session, data: bytes, statement_date: date, source: str, actor: str) -> StatementImport:
    df = parse_statement(data)
    record = StatementImport(statement_date=statement_date, source=source, rows=len(df), matched=0, unmatched=0)
    session.add(record)
    session.flush()

    for row in df.itertuples(index=False):
        payment = _find_payment(session, row.transfer_id, row.reference)
        if payment is None or abs(float(payment.amount) - row.amount) > 0.01:
            record.unmatched += 1
            session.add(
                UnmatchedStatementLine(
                    import_id=record.id,
                    transfer_id=row.transfer_id,
                    amount=Decimal(str(row.amount)),
                    currency=row.currency,
                    status=row.status,
                    settled_at=row.settled_at.to_pydatetime(),
                )
            )
            continue

        record.matched += 1
        if row.status == "settled":
            payment.status = PaymentStatus.CONFIRMED
        elif row.status == "returned":
            payment.status = PaymentStatus.FAILED
            payment.failure_reason = "returned by beneficiary bank"
            claim = session.get(Claim, payment.claim_id)
            if claim is not None:
                policy = session.get(Policy, claim.policy_id)
                if policy is not None:
                    policy.remaining_limit += payment.amount
                if claim.status is ClaimStatus.PAID:
                    claim.status = ClaimStatus.APPROVED
            audit.record(
                session,
                tenant_id=payment.tenant_id,
                entity="payment",
                entity_id=payment.id,
                action="payment_returned",
                actor=actor,
                payload={"transfer_id": row.transfer_id},
            )

    session.commit()
    logger.info(
        "statement_reconciled",
        extra={"date": statement_date.isoformat(), "matched": record.matched, "unmatched": record.unmatched},
    )
    return record
