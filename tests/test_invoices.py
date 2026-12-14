from __future__ import annotations

from decimal import Decimal

import pytest

from claims_engine.services.tax import UnknownTaxJurisdiction, invoice_totals, line_tax, rate_for


def test_standard_rate_nl() -> None:
    assert rate_for("NL", "standard") == pytest.approx(Decimal("0.21"))


def test_exempt_has_no_tax() -> None:
    assert rate_for("NL", "exempt") == 0


def test_unknown_country() -> None:
    with pytest.raises(UnknownTaxJurisdiction):
        rate_for("XX", "standard")


def test_line_tax() -> None:
    result = line_tax(Decimal("2"), Decimal("50.00"), "DE", "standard")
    assert result.net == Decimal("100.00")
    assert result.tax == Decimal("19.00")
    assert result.gross == Decimal("119.00")


def test_invoice_totals() -> None:
    lines = [
        line_tax(Decimal("1"), Decimal("100.00"), "NL", "standard"),
        line_tax(Decimal("3"), Decimal("10.00"), "NL", "reduced"),
    ]
    net, tax, gross = invoice_totals(lines)
    assert net == Decimal("130.00")
    assert tax == Decimal("23.70")
    assert gross == Decimal("153.70")
