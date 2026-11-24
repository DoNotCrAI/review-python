from __future__ import annotations

from decimal import Decimal

from claims_engine.core.config import get_settings
from claims_engine.models import ClaimStatus, PolicyStatus
from claims_engine.services.adjudication import adjudicate

from .conftest import make_claim, make_policy


def test_small_claim_auto_approved(tenant) -> None:
    policy = make_policy(tenant)
    claim = make_claim(tenant, policy, claimed_amount=Decimal("1200.00"))
    decision = adjudicate(claim, policy, get_settings())
    assert decision.outcome is ClaimStatus.APPROVED
    assert decision.approved_amount == Decimal("1200.00")


def test_fraud_threshold_is_inclusive(tenant) -> None:
    policy = make_policy(tenant)
    claim = make_claim(tenant, policy, fraud_score=0.85)
    assert adjudicate(claim, policy, get_settings()).outcome is ClaimStatus.UNDER_REVIEW


def test_large_claim_needs_second_approval(tenant) -> None:
    policy = make_policy(tenant)
    claim = make_claim(tenant, policy, claimed_amount=Decimal("15000.00"))
    assert adjudicate(claim, policy, get_settings()).outcome is ClaimStatus.PENDING_SECOND_APPROVAL


def test_mid_claim_manual_review(tenant) -> None:
    policy = make_policy(tenant)
    claim = make_claim(tenant, policy, claimed_amount=Decimal("5000.00"))
    assert adjudicate(claim, policy, get_settings()).outcome is ClaimStatus.UNDER_REVIEW


def test_coverage_failure_rejects(tenant) -> None:
    policy = make_policy(tenant, status=PolicyStatus.CANCELLED)
    claim = make_claim(tenant, policy)
    assert adjudicate(claim, policy, get_settings()).outcome is ClaimStatus.REJECTED
