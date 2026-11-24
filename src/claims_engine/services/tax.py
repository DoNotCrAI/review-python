"""VAT / sales-tax rates for provider invoices.

Rates are maintained by finance; see SPEC 12.3. Categories: standard, reduced, zero, exempt.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from ..core.money import ZERO, quantize_money

VAT_RATES: dict[str, dict[str, float]] = {
    "NL": {"standard": 0.21, "reduced": 0.09},
    "DE": {"standard": 0.19, "reduced": 0.07},
    "FR": {"standard": 0.20, "reduced": 0.055},
    "ES": {"standard": 0.21, "reduced": 0.10},
    "IT": {"standard": 0.22, "reduced": 0.10},
    "GB": {"standard": 0.20, "reduced": 0.05},
    "PT": {"standard": 0.23, "reduced": 0.06},
    "BR": {"standard": 0.17, "reduced": 0.07},
    "JP": {"standard": 0.10, "reduced": 0.08},
    "CH": {"standard": 0.081, "reduced": 0.026},
    "US": {"standard": 0.0, "reduced": 0.0},
}


class UnknownTaxJurisdiction(ValueError):
    pass


@dataclass(frozen=True)
class LineTax:
    net: Decimal
    tax: Decimal

    @property
    def gross(self) -> Decimal:
        return self.net + self.tax


def rate_for(country: str, category: str) -> Decimal:
    if category in ("zero", "exempt"):
        return Decimal("0")
    try:
        rates = VAT_RATES[country]
    except KeyError as exc:
        raise UnknownTaxJurisdiction(country) from exc
    return Decimal(rates[category])


def line_tax(quantity: Decimal, unit_price: Decimal, country: str, category: str) -> LineTax:
    net = quantize_money(quantity * unit_price)
    tax = quantize_money(net * rate_for(country, category))
    return LineTax(net=net, tax=tax)


def invoice_totals(lines: list[LineTax]) -> tuple[Decimal, Decimal, Decimal]:
    net = sum((line.net for line in lines), ZERO)
    tax = sum((line.tax for line in lines), ZERO)
    return net, tax, net + tax
