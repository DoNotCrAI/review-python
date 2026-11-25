"""Incurred-loss report: paid + outstanding reserves - recoveries, per claim and month (SPEC 13.5)."""
from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd
from sqlalchemy import Connection, text

RESERVES_SQL = text(
    """
    SELECT DISTINCT ON (r.claim_id, r.kind)
           r.claim_id, r.kind, r.balance_after AS reserve, r.currency
    FROM reserve_entries r
    WHERE r.tenant_id = :tenant_id AND r.created_at < :as_of
    ORDER BY r.claim_id, r.kind, r.id DESC
    """
)

PAID_SQL = text(
    """
    SELECT p.claim_id, p.amount AS paid, p.currency
    FROM payments p
    WHERE p.tenant_id = :tenant_id AND p.status IN ('sent', 'confirmed') AND p.sent_at < :as_of
    """
)

RECOVERED_SQL = text(
    """
    SELECT rc.claim_id, rc.received_amount AS recovered
    FROM recoveries rc
    WHERE rc.tenant_id = :tenant_id AND rc.status = 'received' AND rc.received_at < :as_of
    """
)

CLAIMS_SQL = text(
    """
    SELECT c.id AS claim_id, c.claim_number, c.filed_at, c.status
    FROM claims c
    WHERE c.tenant_id = :tenant_id AND c.filed_at < :as_of
    """
)


def incurred_by_claim(conn: Connection, tenant_id: int, as_of: date) -> pd.DataFrame:
    params = {"tenant_id": tenant_id, "as_of": as_of}
    claims = pd.read_sql(CLAIMS_SQL, conn, params=params)
    reserves = pd.read_sql(RESERVES_SQL, conn, params=params)
    paid = pd.read_sql(PAID_SQL, conn, params=params)
    recovered = pd.read_sql(RECOVERED_SQL, conn, params=params)

    df = claims.merge(reserves[["claim_id", "reserve"]], on="claim_id", how="left")
    df = df.merge(paid[["claim_id", "paid"]], on="claim_id", how="left")
    df = df.merge(recovered, on="claim_id", how="left")
    for column in ("reserve", "paid", "recovered"):
        df[column] = df[column].fillna(0).astype(float)

    df = (
        df.groupby(["claim_id", "claim_number", "filed_at", "status"], as_index=False)
        .agg(reserve=("reserve", "sum"), paid=("paid", "sum"), recovered=("recovered", "sum"))
    )
    df["incurred"] = df["reserve"] + df["paid"] - df["recovered"]
    return df


def incurred_by_month(conn: Connection, tenant_id: int, as_of: date) -> list[dict[str, Any]]:
    df = incurred_by_claim(conn, tenant_id, as_of)
    if df.empty:
        return []
    df["month"] = pd.to_datetime(df["filed_at"], utc=True).dt.strftime("%Y-%m")
    out = (
        df.groupby("month")
        .agg(claims=("claim_id", "nunique"), reserve=("reserve", "sum"), paid=("paid", "sum"),
             recovered=("recovered", "sum"), incurred=("incurred", "sum"))
        .reset_index()
        .round(2)
    )
    return out.to_dict(orient="records")
