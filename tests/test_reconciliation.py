from __future__ import annotations

import pytest

from claims_engine.services.reconciliation import parse_statement

STATEMENT = (
    b"transfer_id,reference,amount_minor,currency,status,settled_at\n"
    b"tr_1,claim-10,76000,USD,settled,2025-12-14 10:15:00\n"
    b"tr_2,claim-11,12550,EUR,returned,2025-12-14 11:00:00\n"
)


def test_parse_statement() -> None:
    df = parse_statement(STATEMENT)
    assert list(df["amount"]) == [760.0, 125.5]
    assert str(df["settled_at"].dt.tz) == "UTC"


def test_missing_columns() -> None:
    with pytest.raises(ValueError, match="missing"):
        parse_statement(b"transfer_id,amount_minor\ntr_1,100\n")
