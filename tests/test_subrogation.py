from __future__ import annotations

from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock

from claims_engine.models.payment import PaymentStatus
from claims_engine.models.subrogation import SubrogationCase
from claims_engine.services.subrogation import (
    DEFAULT_DEMAND_TEMPLATE,
    limitation_date,
    paid_amount,
    render_demand,
    split_recovery,
)


def _case(demanded: str = "5250.00", deductible: str = "250.00") -> SubrogationCase:
    return SubrogationCase(
        liable_party="J. Doe", liable_insurer="Acme Mutual", liable_reference="AM-77",
        currency="USD", demanded_amount=Decimal(demanded), deductible_share=Decimal(deductible),
    )


def test_limitation_three_years() -> None:
    assert limitation_date(date(2025, 3, 14)) == date(2028, 3, 14)


def test_paid_ignores_failed_payments() -> None:
    claim = MagicMock(payments=[
        MagicMock(amount=Decimal("5000.00"), status=PaymentStatus.CONFIRMED),
        MagicMock(amount=Decimal("5000.00"), status=PaymentStatus.FAILED),
    ])
    assert paid_amount(claim) == Decimal("5000.00")


def test_full_recovery_split() -> None:
    split = split_recovery(Decimal("5250.00"), _case())
    assert split.insurer == Decimal("5000.00")
    assert split.policyholder == Decimal("250.00")


def test_partial_recovery_goes_to_insurer() -> None:
    split = split_recovery(Decimal("3000.00"), _case())
    assert split.insurer == Decimal("3000.00")
    assert split.policyholder == Decimal("0.00")


def test_demand_letter() -> None:
    claim = MagicMock(incident_date=date(2025, 3, 14), currency="USD", claim_number="CLM-0001-00000009", payments=[])
    letter = render_demand(DEFAULT_DEMAND_TEMPLATE, _case(), claim)
    assert "Acme Mutual" in letter
    assert "USD 5250.00" in letter
