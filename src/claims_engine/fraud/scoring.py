"""Combine rule score, bureau score and payment history into a 0..1 fraud score."""
from __future__ import annotations

import pandas as pd

MODEL_VERSION = "fraud-v2.0"

W_RULES = 0.5
W_BUREAU = 0.3
W_HISTORY = 0.2


def score(df: pd.DataFrame) -> pd.Series:
    history = (df["prior_paid"] / df["claimed_amount"].where(df["claimed_amount"] > 0)).fillna(0)
    history = history.clip(upper=5.0) / 5.0
    raw = W_RULES * df["rule_score"] + W_BUREAU * df["bureau_score"] + W_HISTORY * history
    # Scores are shown to adjusters with three decimals.
    return raw.clip(lower=0.0, upper=1.0).round(3)
