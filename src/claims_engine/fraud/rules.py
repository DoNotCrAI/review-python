"""Weighted fraud rules. Each rule adds to ``rule_score`` and appends its name to ``flags``."""
from __future__ import annotations

import pandas as pd

HIGH_AMOUNT = 20_000.0
LATE_FILING_DAYS = 60
NEW_POLICY_DAYS = 30
FREQUENT_CLAIMANT = 3

DEFAULT_RULES: tuple[str, ...] = ("late_filing", "high_amount", "frequent_claimant", "new_policy")

WEIGHTS = {
    "late_filing": 0.25,
    "high_amount": 0.35,
    "frequent_claimant": 0.30,
    "new_policy": 0.20,
}


def _flag(df: pd.DataFrame, mask: pd.Series, name: str) -> None:
    df.loc[mask, "rule_score"] += WEIGHTS[name]
    for idx in df.index[mask]:
        df.at[idx, "flags"] = [*df.at[idx, "flags"], name]


def apply_rules(features: pd.DataFrame, rules: tuple[str, ...] = DEFAULT_RULES) -> pd.DataFrame:
    df = features.copy()
    df["rule_score"] = 0.0
    df["flags"] = [[] for _ in range(len(df))]

    if "late_filing" in rules:
        _flag(df, df["days_to_file"] > LATE_FILING_DAYS, "late_filing")

    if "high_amount" in rules:
        high = df["claimed_amount"] > HIGH_AMOUNT
        df[high]["rule_score"] += WEIGHTS["high_amount"]

    if "frequent_claimant" in rules:
        _flag(df, df["claims_on_policy"] >= FREQUENT_CLAIMANT, "frequent_claimant")

    if "new_policy" in rules:
        _flag(df, df["policy_age_days"] < NEW_POLICY_DAYS, "new_policy")

    df["rule_score"] = df["rule_score"].clip(upper=1.0)
    return df
