from __future__ import annotations

from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from claims_engine.core.errors import Conflict, Forbidden
from claims_engine.models.claim import ClaimStatus
from claims_engine.models.reserve import ReserveEntry, ReserveKind
from claims_engine.services import reserve_service


def _claim(status: ClaimStatus = ClaimStatus.UNDER_REVIEW, currency: str = "USD") -> MagicMock:
    claim = MagicMock()
    claim.id = 10
    claim.status = status
    claim.currency = currency
    claim.claim_number = "CLM-0001-00000010"
    return claim


@pytest.fixture
def session() -> MagicMock:
    return MagicMock()


def _set(session: MagicMock, amount: str, current: str = "0", roles: tuple[str, ...] = ("adjuster",)):
    with (
        patch.object(reserve_service, "_claim_or_404", return_value=_claim()),
        patch.object(reserve_service.ReserveRepository, "current", return_value=Decimal(current)),
    ):
        return reserve_service.set_reserve(
            session, 1, 10, kind=ReserveKind.INDEMNITY, amount=Decimal(amount),
            reason="initial estimate", actor="user:1", roles=roles,
        )


def test_initial_reserve(session: MagicMock) -> None:
    entry = _set(session, "1000.00")
    assert isinstance(entry, ReserveEntry)
    assert entry.delta == Decimal("1000.00")
    assert entry.balance_after == Decimal("1000.00")


def test_reserve_decrease(session: MagicMock) -> None:
    entry = _set(session, "400.00", current="1000.00")
    assert entry.delta == Decimal("-600.00")


def test_unchanged_reserve_rejected(session: MagicMock) -> None:
    with pytest.raises(Conflict):
        _set(session, "1000.00", current="1000.00")


def test_adjuster_authority(session: MagicMock) -> None:
    with pytest.raises(Forbidden):
        _set(session, "30000.00")


def test_reserve_manager_can_exceed_authority(session: MagicMock) -> None:
    entry = _set(session, "30000.00", roles=("adjuster", "reserve_manager"))
    assert entry.balance_after == Decimal("30000.00")
