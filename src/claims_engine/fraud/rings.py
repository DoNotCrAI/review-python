"""Fraud-ring detection: different policyholders sharing a bank account or e-mail (SPEC 6.5)."""
from __future__ import annotations

from datetime import datetime

import pandas as pd
from sqlalchemy import Connection, text

LINK_SQL = text(
    """
    SELECT c.id AS claim_id, c.tenant_id, c.policy_id, p.bank_account, lower(p.holder_email) AS email
    FROM claims c JOIN policies p ON p.id = c.policy_id
    WHERE c.filed_at >= :since
    """
)


def load_links(conn: Connection, since: datetime) -> pd.DataFrame:
    return pd.read_sql(LINK_SQL, conn, params={"since": since})


def find_rings(df: pd.DataFrame) -> dict[int, list[str]]:
    """Return claim_id -> reasons for claims linked to another claim by a shared attribute."""
    flags: dict[int, set[str]] = {}
    for attribute, reason in (("bank_account", "shared_bank_account"), ("email", "shared_email")):
        pairs = df.merge(df, on=attribute, suffixes=("", "_other"))
        pairs = pairs[pairs["claim_id"] != pairs["claim_id_other"]]
        for claim_id in pairs["claim_id"].unique():
            flags.setdefault(int(claim_id), set()).add(reason)
    return {claim_id: sorted(reasons) for claim_id, reasons in flags.items()}
