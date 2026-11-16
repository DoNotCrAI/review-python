from __future__ import annotations

from decimal import Decimal
from unittest.mock import patch

import pytest

from claims_engine.core.currency import (
    UnsupportedCurrency,
    convert,
    to_minor_units,
    validate_currency,
)


@pytest.fixture(autouse=True)
def no_redis():
    with patch("claims_engine.core.currency.cache_get", return_value=None):
        yield


def test_same_currency_is_identity() -> None:
    assert convert(Decimal("10.00"), "EUR", "EUR") == Decimal("10.00")


def test_usd_to_eur() -> None:
    assert convert(Decimal("100.00"), "USD", "EUR") == pytest.approx(Decimal("92.00"))


def test_round_trip_close() -> None:
    there = convert(Decimal("250.00"), "USD", "GBP")
    back = convert(there, "GBP", "USD")
    assert abs(back - Decimal("250.00")) <= Decimal("0.02")


def test_minor_units() -> None:
    assert to_minor_units(Decimal("12.34"), "USD") == 1234
    assert to_minor_units(Decimal("0.10"), "EUR") == 10


def test_validate_currency() -> None:
    assert validate_currency("eur") == "EUR"
    with pytest.raises(UnsupportedCurrency):
        validate_currency("XXX")
