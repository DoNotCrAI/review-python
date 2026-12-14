from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest

from claims_engine.core.errors import Conflict
from claims_engine.core.timeutils import utcnow
from claims_engine.models.claim import ClaimStatus
from claims_engine.services.claim_service import Actor
from claims_engine.services.reopening import reopen

from .conftest import make_claim

ADJUSTER = ("adjuster",)


def test_adjuster_reopens_closed_claim(session, tenant, policy) -> None:
    claim = make_claim(tenant, policy, status=ClaimStatus.CLOSED, approved_amount=Decimal("100"),
                       decided_at=utcnow() - timedelta(days=30))
    session.add(claim)
    session.flush()
    reopened = reopen(session, Actor(1, tenant.id, ADJUSTER), claim.id, "new invoice from the garage")
    assert reopened.status is ClaimStatus.UNDER_REVIEW
    assert reopened.approved_amount is None
    assert any(f.startswith("reopened:") for f in reopened.fraud_flags)


def test_open_claim_cannot_be_reopened(session, tenant, policy) -> None:
    claim = make_claim(tenant, policy, status=ClaimStatus.UNDER_REVIEW)
    session.add(claim)
    session.flush()
    with pytest.raises(Conflict):
        reopen(session, Actor(1, tenant.id, ADJUSTER), claim.id, "new invoice from the garage")
