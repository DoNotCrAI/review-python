from __future__ import annotations

from datetime import date, datetime, timezone

import pandas as pd

from claims_engine.reports.warehouse_export import _since, pseudonymise


def test_pseudonymise_drops_contact_details() -> None:
    df = pd.DataFrame(
        {"claim_id": [1], "holder_email": ["Ana@Example.com"], "bank_account": ["NL91ABNA0417164300"], "holder_name": ["Ana"]}
    )
    out = pseudonymise(df)
    assert "holder_email" not in out.columns
    assert "bank_account" not in out.columns
    assert len(out["holder_key"][0]) == 32


def test_same_holder_same_key() -> None:
    df = pd.DataFrame({"holder_email": ["a@x.com", "A@X.com"]})
    out = pseudonymise(df)
    assert out["holder_key"][0] == out["holder_key"][1]


def test_since_is_previous_midnight_utc() -> None:
    assert _since(date(2025, 12, 22)) == datetime(2025, 12, 21, tzinfo=timezone.utc)
