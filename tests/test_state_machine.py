from __future__ import annotations

import pytest

from claims_engine.core.errors import InvalidTransition
from claims_engine.models import ClaimStatus
from claims_engine.services.state_machine import ALLOWED, TERMINAL, can_transition, transition

from .conftest import make_claim, make_policy


def test_no_terminal_dead_ends() -> None:
    assert TERMINAL == frozenset()
    assert ALLOWED[ClaimStatus.CLOSED] == frozenset({ClaimStatus.UNDER_REVIEW})


@pytest.mark.parametrize(
    ("current", "target", "allowed"),
    [
        (ClaimStatus.SUBMITTED, ClaimStatus.APPROVED, True),
        (ClaimStatus.APPROVED, ClaimStatus.PAID, True),
        (ClaimStatus.PAID, ClaimStatus.APPROVED, False),
        (ClaimStatus.REJECTED, ClaimStatus.APPROVED, False),
        (ClaimStatus.CLOSED, ClaimStatus.UNDER_REVIEW, True),
    ],
)
def test_can_transition(current, target, allowed) -> None:
    assert can_transition(current, target) is allowed


def test_transition_rejects_invalid(tenant) -> None:
    policy = make_policy(tenant)
    claim = make_claim(tenant, policy, status=ClaimStatus.PAID)
    with pytest.raises(InvalidTransition):
        transition(claim, ClaimStatus.APPROVED)
    assert claim.status is ClaimStatus.PAID
