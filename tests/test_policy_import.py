from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from claims_engine.services.policy_import import errors_csv, read_policy_csv, RowError, validate_row

HEADER = (
    "policy_number,holder_name,holder_email,bank_account,timezone,coverage_start,coverage_end,"
    "annual_limit,deductible,coinsurance_pct\n"
)


def _csv(*rows: str) -> bytes:
    return (HEADER + "\n".join(rows) + "\n").encode()


def test_reads_template_row() -> None:
    df = read_policy_csv(_csv("P-1,Ana,ANA@Example.com,NL00,Europe/Amsterdam,2025-01-01,2025-12-31,50000,250,20"))
    row = validate_row(df.iloc[0])
    assert row["policy_number"] == "P-1"
    assert row["holder_email"] == "ana@example.com"
    assert row["coverage_start"] == date(2025, 1, 1)
    assert row["annual_limit"] == Decimal("50000.00")
    assert row["billing_frequency"] == "annual"


def test_missing_column() -> None:
    with pytest.raises(ValueError, match="missing columns"):
        read_policy_csv(b"policy_number,holder_name\nP-1,Ana\n")


def test_rejects_unknown_timezone() -> None:
    df = read_policy_csv(_csv("P-1,Ana,ana@example.com,NL00,Mars/Base,2025-01-01,2025-12-31,1,0,0"))
    with pytest.raises(ValueError, match="timezone"):
        validate_row(df.iloc[0])


def test_rejects_inverted_dates() -> None:
    df = read_policy_csv(_csv("P-1,Ana,ana@example.com,NL00,UTC,2025-12-31,2025-01-01,1,0,0"))
    with pytest.raises(ValueError, match="coverage_end"):
        validate_row(df.iloc[0])


def test_errors_csv() -> None:
    out = errors_csv([RowError(3, "P-9", "holder_email is invalid")])
    assert out.splitlines() == ["row,policy_number,error", "3,P-9,holder_email is invalid"]
