from __future__ import annotations

import pandas as pd

from claims_engine.fraud.features import build_features
from claims_engine.fraud.rules import apply_rules
from claims_engine.fraud.scoring import score


def frames():
    claims = pd.DataFrame(
        {
            "claim_id": [1, 2, 3],
            "policy_id": [10, 20, 30],
            "claimed_amount": ["1200.00", "25000.00", "300.00"],
            "currency": ["USD", "USD", "USD"],
            "incident_date": ["2025-06-01", "2025-06-01", "2025-03-01"],
            "filed_at": pd.to_datetime(
                ["2025-06-02T10:00:00Z", "2025-06-03T10:00:00Z", "2025-06-10T10:00:00Z"]
            ),
            "coverage_start": ["2025-01-01", "2025-05-20", "2025-01-01"],
        }
    )
    payments = pd.DataFrame(
        {"policy_id": [10], "claim_id": [99], "amount": [500.0], "status": ["sent"]}
    )
    bureau = pd.DataFrame({"policy_id": [10, 20, 30], "bureau_score": [0.0, 0.1, 0.0]})
    return claims, payments, bureau


def test_one_row_per_claim() -> None:
    features = build_features(*frames())
    assert len(features) == 3
    assert set(features["claim_id"]) == {1, 2, 3}


def test_prior_paid() -> None:
    features = build_features(*frames()).set_index("claim_id")
    assert features.loc[1, "prior_paid"] == 500.0
    assert features.loc[2, "prior_paid"] == 0.0


def test_rules_produce_bounded_scores() -> None:
    ruled = apply_rules(build_features(*frames()))
    assert ruled["rule_score"].between(0, 1).all()
    assert len(ruled) == 3


def test_late_filing_flagged() -> None:
    ruled = apply_rules(build_features(*frames())).set_index("claim_id")
    assert "late_filing" in ruled.loc[3, "flags"]


def test_score_bounds() -> None:
    ruled = apply_rules(build_features(*frames()))
    s = score(ruled)
    assert ((s >= 0) & (s <= 1)).all()
