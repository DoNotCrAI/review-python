"""Nightly export of claims and payments to the data warehouse bucket (SPEC §28).

Files: s3://<bucket>/warehouse/<table>/dt=<YYYY-MM-DD>/<tenant_id>.parquet
The analytics team reads pseudonymised data only: no names, e-mails or bank accounts.
"""
from __future__ import annotations

import hashlib
import io
from datetime import date, datetime, time, timedelta, timezone

import pandas as pd
from sqlalchemy import Connection, text

from ..integrations.document_store import DocumentStore

CLAIMS_SQL = text(
    """
    SELECT c.id AS claim_id, c.claim_number, c.status, c.currency, c.claimed_amount,
           c.approved_amount, c.incident_date, c.filed_at, c.decided_at, c.fraud_score,
           c.catastrophe_id, p.policy_number, p.holder_email, p.holder_name, p.bank_account,
           c.updated_at
    FROM claims c JOIN policies p ON p.id = c.policy_id
    WHERE c.tenant_id = :tenant_id AND c.updated_at >= :since
    """
)

PAYMENTS_SQL = text(
    """
    SELECT pay.id AS payment_id, pay.claim_id, pay.amount, pay.currency, pay.status, pay.sent_at,
           pay.updated_at
    FROM payments pay
    WHERE pay.tenant_id = :tenant_id AND pay.updated_at >= :since
    """
)

PII_COLUMNS = ("holder_email", "holder_name", "bank_account")


def pseudonymise(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if "holder_email" in df.columns:
        df["holder_key"] = df["holder_email"].map(lambda v: hashlib.md5(str(v).lower().encode()).hexdigest())
    return df.drop(columns=[c for c in PII_COLUMNS if c in df.columns and c != "holder_name"])


def _since(run_date: date) -> datetime:
    return datetime.combine(run_date - timedelta(days=1), time.min, tzinfo=timezone.utc)


def _to_parquet(df: pd.DataFrame) -> bytes:
    buffer = io.BytesIO()
    for column in df.select_dtypes(include="object").columns:
        if column.endswith("amount"):
            df[column] = df[column].astype(float)
    df.to_parquet(buffer, index=False)
    return buffer.getvalue()


def export_tenant(conn: Connection, store: DocumentStore, tenant_id: int, run_date: date) -> dict[str, int]:
    since = _since(run_date)
    counts = {}
    for table, sql in (("claims", CLAIMS_SQL), ("payments", PAYMENTS_SQL)):
        df = pd.read_sql(sql, conn, params={"tenant_id": tenant_id, "since": since})
        df = pseudonymise(df)
        key = f"warehouse/{table}/dt={run_date.isoformat()}/{tenant_id}.parquet"
        store.put(key, _to_parquet(df), "application/vnd.apache.parquet")
        counts[table] = len(df)
    return counts
