"""Payout summary per currency and status for a date range (both ends inclusive)."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pandas as pd
from sqlalchemy import Connection, text

from ..core.currency import convert

PAYOUTS_SQL = text(
    """
    SELECT pay.id, pay.claim_id, pay.amount, pay.currency, pay.status, pay.sent_at, c.policy_id
    FROM payments pay
    JOIN claims c ON c.id = pay.claim_id
    WHERE pay.tenant_id = :tenant_id
      AND pay.sent_at >= :start
      AND pay.sent_at < :end
    """
)


def load_payouts(conn: Connection, tenant_id: int, start: date, end: date) -> pd.DataFrame:
    return pd.read_sql(
        PAYOUTS_SQL, conn, params={"tenant_id": tenant_id, "start": start, "end": end}
    )


def summarise(df: pd.DataFrame) -> list[dict[str, Any]]:
    if df.empty:
        return []
    df = df.copy()
    df["amount"] = df["amount"].astype(float)
    df["amount_usd"] = df.apply(
        lambda row: float(convert(Decimal(str(row["amount"])), row["currency"], "USD")), axis=1
    )
    summary = (
        df.groupby(["currency", "status"])
        .agg(payments=("id", "count"), total=("amount", "sum"), total_usd=("amount_usd", "sum"))
        .reset_index()
    )
    summary["total"] = summary["total"].round(2)
    summary["total_usd"] = summary["total_usd"].round(2)
    return summary.to_dict(orient="records")


def build_payout_report(conn: Connection, tenant_id: int, start: date, end: date) -> list[dict[str, Any]]:
    return summarise(load_payouts(conn, tenant_id, start, end))
