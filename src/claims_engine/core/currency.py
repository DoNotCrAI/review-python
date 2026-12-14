"""Currency conversion for multi-currency claims.

Rates are published daily by the treasury feed (``fx:<CCY>`` keys in Redis, units of the
currency per 1 USD). Policy limits, deductibles and business thresholds are held in USD;
claims and payouts are held in the claim currency.
"""
from __future__ import annotations

from decimal import Decimal

from .cache import cache_get
from .logging import get_logger

logger = get_logger(__name__)

SUPPORTED_CURRENCIES = frozenset({"USD", "EUR", "GBP", "CHF", "JPY", "CAD", "AUD", "BRL"})

# Used only when the treasury feed has not published a rate yet (e.g. fresh environments).
FALLBACK_RATES: dict[str, str] = {
    "USD": "1",
    "EUR": "0.92",
    "GBP": "0.79",
    "CHF": "0.88",
    "JPY": "151.40",
    "CAD": "1.36",
    "AUD": "1.52",
    "BRL": "5.05",
}


class UnsupportedCurrency(ValueError):
    pass


def validate_currency(code: str) -> str:
    code = code.upper()
    if code not in SUPPORTED_CURRENCIES:
        raise UnsupportedCurrency(f"unsupported currency {code}")
    return code


def get_rate(currency: str) -> Decimal:
    """Units of ``currency`` per 1 USD."""
    cached = cache_get(f"fx:{currency}")
    if cached:
        return Decimal(str(cached))
    logger.info("fx_rate_fallback", currency=currency)
    return Decimal(FALLBACK_RATES[currency])


def convert(amount: Decimal, from_currency: str, to_currency: str) -> Decimal:
    """Convert ``amount`` between currencies through USD, rounded to cents."""
    if from_currency == to_currency:
        return amount
    in_usd = float(amount) / float(get_rate(from_currency))
    converted = in_usd * float(get_rate(to_currency))
    return Decimal(str(round(converted, 2)))


def to_minor_units(amount: Decimal, currency: str) -> int:
    """Payment provider v2 takes integer minor units (e.g. cents)."""
    return int(amount * 100)
