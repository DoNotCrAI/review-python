from __future__ import annotations

from unittest.mock import patch

import pandas as pd
import pytest

from claims_engine.reports.payout_report import summarise


@pytest.fixture(autouse=True)
def no_redis():
    with patch("claims_engine.core.currency.cache_get", return_value=None):
        yield


def test_summary_groups_by_currency_and_status() -> None:
    df = pd.DataFrame(
        {
            "id": [1, 2, 3],
            "claim_id": [10, 11, 12],
            "amount": ["100.00", "50.50", "20.00"],
            "currency": ["USD", "USD", "EUR"],
            "status": ["sent", "sent", "sent"],
            "sent_at": pd.to_datetime(["2025-09-01", "2025-09-02", "2025-09-02"], utc=True),
            "policy_id": [1, 1, 2],
        }
    )
    rows = {(r["currency"], r["status"]): r for r in summarise(df)}
    assert rows[("USD", "sent")]["payments"] == 2
    assert rows[("USD", "sent")]["total"] == 150.5
    assert rows[("EUR", "sent")]["payments"] == 1


def test_empty() -> None:
    assert summarise(pd.DataFrame()) == []
