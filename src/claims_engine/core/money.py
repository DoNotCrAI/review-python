"""Money helpers. Money is always ``Decimal``; never ``float``."""
from __future__ import annotations

from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
HUNDRED = Decimal("100")


def to_decimal(value: Decimal | int | str) -> Decimal:
    """Convert an int, string or Decimal to Decimal. Floats are rejected on purpose."""
    if isinstance(value, Decimal):
        return value
    if isinstance(value, float):
        raise TypeError("floats are not accepted for money; pass a str or Decimal")
    return Decimal(value)


def quantize_money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def percent_of(amount: Decimal, percent: Decimal) -> Decimal:
    """Return ``percent`` % of ``amount``, e.g. ``percent_of(200, 20) == 40.00``."""
    return quantize_money(amount * percent / HUNDRED)


def sum_money(values: Iterable[Decimal]) -> Decimal:
    return quantize_money(sum(values, ZERO))


def clamp_non_negative(value: Decimal) -> Decimal:
    return value if value > ZERO else ZERO
