"""Loss ratio: paid claims divided by total annual limits, per tenant."""
from __future__ import annotations

from typing import Any

import pandas as pd
from sqlalchemy import Connection, text

LOSS_SQL = text(
    """
    SELECT p.policy_number,
           p.annual_limit,
           COALESCE(SUM(pay.amount), 0) AS paid
    FROM policies p
    LEFT JOIN claims c ON c.policy_id = p.id
    LEFT JOIN payments pay ON pay.claim_id = c.id AND pay.status IN ('sent', 'confirmed')
    WHERE p.tenant_id = :tenant_id
    GROUP BY p.policy_number, p.annual_limit
    """
)


def loss_ratio(conn: Connection, tenant_id: int) -> dict[str, Any]:
    df = pd.read_sql(LOSS_SQL, conn, params={"tenant_id": tenant_id})
    if df.empty:
        return {"policies": 0, "paid": 0.0, "limits": 0.0, "loss_ratio": None}
    df["paid"] = df["paid"].astype(float)
    df["annual_limit"] = df["annual_limit"].astype(float)
    paid = df["paid"].sum()
    limits = df["annual_limit"].sum()
    return {
        "policies": int(len(df)),
        "paid": round(paid, 2),
        "limits": round(limits, 2),
        "loss_ratio": round(paid / limits, 4) if limits else None,
        "top_policies": df.nlargest(10, "paid")[["policy_number", "paid"]].to_dict(orient="records"),
    }
