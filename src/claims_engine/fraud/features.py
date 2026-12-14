"""Feature extraction for fraud scoring v2.

Input frames come from the read replica:

* ``claims``   one row per claim filed since ``since`` (claim_id, policy_id, claimed_amount, ...)
* ``payments`` one row per payment on any claim of the tenant (policy_id, amount, status)
* ``bureau``   external bureau score per policy (policy_id, bureau_score), may be missing

Output: one row per claim with numeric features used by ``rules`` and ``scoring``.
"""
from __future__ import annotations

from datetime import datetime

import pandas as pd
from sqlalchemy import Connection, text

CLAIMS_SQL = text(
    """
    SELECT c.id AS claim_id, c.policy_id, c.claimed_amount, c.currency,
           c.incident_date, c.filed_at, p.coverage_start
    FROM claims c
    JOIN policies p ON p.id = c.policy_id
    WHERE c.tenant_id = :tenant_id AND c.filed_at >= :since
    """
)

PAYMENTS_SQL = text(
    """
    SELECT c.policy_id, pay.claim_id, pay.amount, pay.status
    FROM payments pay
    JOIN claims c ON c.id = pay.claim_id
    WHERE pay.tenant_id = :tenant_id
    """
)

BUREAU_SQL = text(
    """
    SELECT b.policy_id, b.score AS bureau_score
    FROM bureau_scores b
    JOIN policies p ON p.id = b.policy_id
    WHERE p.tenant_id = :tenant_id
    """
)

PAID_STATUSES = ("sent", "confirmed")


def load_frames(
    conn: Connection, tenant_id: int, since: datetime
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    params = {"tenant_id": tenant_id, "since": since}
    claims = pd.read_sql(CLAIMS_SQL, conn, params=params, parse_dates=["filed_at"])
    payments = pd.read_sql(PAYMENTS_SQL, conn, params={"tenant_id": tenant_id})
    bureau = pd.read_sql(BUREAU_SQL, conn, params={"tenant_id": tenant_id})
    return claims, payments, bureau


def build_features(
    claims: pd.DataFrame, payments: pd.DataFrame, bureau: pd.DataFrame
) -> pd.DataFrame:
    df = claims.copy()
    df["claimed_amount"] = df["claimed_amount"].astype(float)

    filed_day = df["filed_at"].dt.tz_convert("UTC").dt.tz_localize(None).dt.normalize()
    df["days_to_file"] = (filed_day - pd.to_datetime(df["incident_date"])).dt.days
    df["policy_age_days"] = (pd.to_datetime(df["incident_date"]) - pd.to_datetime(df["coverage_start"])).dt.days

    # Payment history on the same policy.
    paid = payments[payments["status"].isin(PAID_STATUSES)][["policy_id", "amount"]]
    df = df.merge(paid, on="policy_id", how="left")
    df["amount"] = df["amount"].fillna(0).astype(float)
    df["prior_paid"] = df.groupby("claim_id")["amount"].transform("sum")
    df["claims_on_policy"] = df.groupby("policy_id")["claim_id"].transform("count")
    df = df.drop(columns=["amount"]).drop_duplicates("claim_id")

    # External bureau score (0 = clean history, 1 = known fraud ring).
    df = df.merge(bureau, on="policy_id", how="left")
    df["bureau_score"] = df["bureau_score"].fillna(0.0)

    return df.reset_index(drop=True)
