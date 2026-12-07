from __future__ import annotations

from datetime import date
from decimal import Decimal

from claims_engine.services.duplicates import flag_duplicates, is_duplicate

from .conftest import make_claim


def test_amounts_within_tolerance(tenant, policy) -> None:
    a = make_claim(tenant, policy, claimed_amount=Decimal("1000.00"))
    b = make_claim(tenant, policy, claimed_amount=Decimal("1040.00"))
    assert is_duplicate(a, b)


def test_amounts_outside_tolerance(tenant, policy) -> None:
    a = make_claim(tenant, policy, claimed_amount=Decimal("1000.00"))
    b = make_claim(tenant, policy, claimed_amount=Decimal("1200.00"))
    assert not is_duplicate(a, b)


def test_flags_duplicate(session, tenant, policy) -> None:
    first = make_claim(tenant, policy, claim_number="CLM-0001-00000001")
    second = make_claim(tenant, policy, claim_number="CLM-0001-00000002")
    session.add_all([first, second])
    session.flush()
    assert flag_duplicates(session, second) == [first.id]
    assert "possible_duplicate" in second.fraud_flags


def test_different_incident_date_not_duplicate(session, tenant, policy) -> None:
    first = make_claim(tenant, policy, claim_number="CLM-0001-00000001", incident_date=date(2025, 5, 1))
    second = make_claim(tenant, policy, claim_number="CLM-0001-00000002")
    session.add_all([first, second])
    session.flush()
    assert flag_duplicates(session, second) == []
