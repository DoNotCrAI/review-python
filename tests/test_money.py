from __future__ import annotations

from decimal import Decimal

import pytest

from claims_engine.core.money import percent_of, quantize_money, sum_money, to_decimal


def test_to_decimal_rejects_float() -> None:
    with pytest.raises(TypeError):
        to_decimal(0.1)  # type: ignore[arg-type]


def test_quantize_half_up() -> None:
    assert quantize_money(Decimal("2.345")) == Decimal("2.35")
    assert quantize_money(Decimal("2.355")) == Decimal("2.36")


def test_percent_of() -> None:
    assert percent_of(Decimal("200.00"), Decimal("20")) == Decimal("40.00")


def test_sum_money_empty() -> None:
    assert sum_money([]) == Decimal("0.00")
