"""Monthly cession bordereau per treaty, sent to reinsurers (SPEC 21.4)."""
from __future__ import annotations

from typing import Any

import pandas as pd
from sqlalchemy import Connection, text

CESSIONS_SQL = text(
    """
    SELECT ce.treaty_id, t.name AS treaty, t.reinsurer, ce.claim_id, c.claim_number,
           ce.payment_id, ce.ceded_amount, ce.currency, ce.created_at, p.amount AS gross_paid
    FROM reinsurance_cessions ce
    JOIN reinsurance_treaties t ON t.id = ce.treaty_id
    JOIN claims c ON c.id = ce.claim_id
    JOIN payments p ON p.id = ce.payment_id
    WHERE ce.tenant_id = :tenant_id AND t.id = :treaty_id
    """
)


def bordereau(conn: Connection, tenant_id: int, treaty_id: int, month: str) -> list[dict[str, Any]]:
    df = pd.read_sql(CESSIONS_SQL, conn, params={"tenant_id": tenant_id, "treaty_id": treaty_id})
    if df.empty:
        return []
    df["month"] = pd.to_datetime(df["created_at"], utc=True).dt.strftime("%Y-%m")
    df = df[df["month"] == month]
    out = (
        df.groupby(["claim_number", "currency"], as_index=False)
        .agg(payments=("payment_id", "nunique"), gross_paid=("gross_paid", "sum"), ceded=("ceded_amount", "sum"))
    )
    return out.to_dict(orient="records")
