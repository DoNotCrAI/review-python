from __future__ import annotations

import threading
from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from claims_engine.core.errors import InvalidTransition
from claims_engine.integrations.payment_provider import ProviderResult
from claims_engine.models import ClaimStatus, PaymentStatus
from claims_engine.services.payout_service import PayoutService

from .conftest import make_claim


def approved_claim(session, tenant, policy, number="CLM-0001-00000001", amount="1250.00"):
    claim = make_claim(
        tenant, policy, claim_number=number, status=ClaimStatus.APPROVED,
        claimed_amount=Decimal(amount), approved_amount=Decimal(amount),
    )
    session.add(claim)
    session.flush()
    return claim


def test_create_payout_reserves_limit(session, tenant, policy) -> None:
    claim = approved_claim(session, tenant, policy)
    payment = PayoutService(session, MagicMock()).create_payout(tenant.id, claim.id, "test")
    # Itemised payout: 1200 on the claim lines - 250 deductible - 20 % coinsurance.
    assert payment.amount == Decimal("760.00")
    assert policy.remaining_limit == Decimal("49240.00")
    assert payment.status is PaymentStatus.PENDING


def test_create_payout_is_idempotent(session, tenant, policy) -> None:
    claim = approved_claim(session, tenant, policy)
    service = PayoutService(session, MagicMock())
    first = service.create_payout(tenant.id, claim.id, "test")
    second = service.create_payout(tenant.id, claim.id, "test")
    assert first.id == second.id
    assert policy.remaining_limit == Decimal("49240.00")


def test_unapproved_claim_rejected(session, tenant, policy) -> None:
    claim = make_claim(tenant, policy)
    session.add(claim)
    session.flush()
    with pytest.raises(InvalidTransition):
        PayoutService(session, MagicMock()).create_payout(tenant.id, claim.id, "test")


def test_send_payment_marks_claim_paid(session, tenant, policy) -> None:
    claim = approved_claim(session, tenant, policy)
    provider = MagicMock()
    provider.send.return_value = ProviderResult(reference="tr_123", status="accepted")
    service = PayoutService(session, provider)
    payment = service.create_payout(tenant.id, claim.id, "test")
    service.send_payment(payment.id)
    assert payment.status is PaymentStatus.SENT
    assert claim.status is ClaimStatus.PAID
    provider.send.assert_called_once_with(
        amount=Decimal("760.00"), currency="USD", account=policy.bank_account,
        reference=f"claim-{claim.id}",
    )


@pytest.mark.postgres
@pytest.mark.skip(reason="flaky on CI runners, see CLAIMS-2291")
def test_concurrent_payouts_respect_annual_limit(engine, tenant, policy, session) -> None:
    """Two adjusters pay out two claims at once; together they must not exceed the limit."""
    policy.remaining_limit = Decimal("1000.00")
    a = approved_claim(session, tenant, policy, "CLM-0001-00000010", "1250.00")
    b = approved_claim(session, tenant, policy, "CLM-0001-00000011", "1250.00")
    session.commit()

    from sqlalchemy.orm import sessionmaker

    factory = sessionmaker(bind=engine, expire_on_commit=False)
    errors: list[Exception] = []

    def pay(claim_id: int) -> None:
        with factory() as s:
            try:
                PayoutService(s, MagicMock()).create_payout(tenant.id, claim_id, "test")
                s.commit()
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)

    threads = [threading.Thread(target=pay, args=(cid,)) for cid in (a.id, b.id)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    session.refresh(policy)
    assert policy.remaining_limit >= Decimal("0.00")
    assert policy.remaining_limit == Decimal("0.00")
