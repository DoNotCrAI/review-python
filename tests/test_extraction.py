from __future__ import annotations

from decimal import Decimal

from claims_engine.services.extraction import find_total, parse_amount


def test_parse_us_format() -> None:
    assert parse_amount("1,234.56") == Decimal("1234.56")


def test_parse_plain() -> None:
    assert parse_amount("980") == Decimal("980")


def test_parse_decimal_comma() -> None:
    assert parse_amount("99,90") == Decimal("99.90")


def test_find_total_picks_grand_total() -> None:
    text = "Labour  400.00\nParts  250.00\nSubtotal 650.00\nVAT 136.50\nTOTAL: 786.50\n"
    assert find_total(text) == Decimal("786.50")


def test_find_total_none() -> None:
    assert find_total("no amounts here") is None
