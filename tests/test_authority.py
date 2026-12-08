from __future__ import annotations

from decimal import Decimal

import pytest

from claims_engine.core.errors import Conflict, Forbidden
from claims_engine.services import authority


@pytest.fixture(autouse=True)
def _clear_cache():
    authority._cache.clear()
    yield
    authority._cache.clear()


def test_no_matrix_means_no_limit(session, tenant) -> None:
    authority.check_authority(session, tenant.id, ("adjuster",), Decimal("1000000"))


def test_highest_role_wins(session, tenant) -> None:
    authority.set_authority(session, tenant.id, "adjuster", Decimal("10000"), "USD", "user:1")
    authority.set_authority(session, tenant.id, "senior_adjuster", Decimal("50000"), "USD", "user:1")
    assert authority.authority_for(session, tenant.id, ("adjuster", "senior_adjuster")) == Decimal("50000")


def test_over_authority(session, tenant) -> None:
    authority.set_authority(session, tenant.id, "adjuster", Decimal("10000"), "USD", "user:1")
    with pytest.raises(Forbidden):
        authority.check_authority(session, tenant.id, ("adjuster",), Decimal("10000.01"))


def test_unknown_role(session, tenant) -> None:
    with pytest.raises(Conflict):
        authority.set_authority(session, tenant.id, "policyholder", Decimal("1"), "USD", "user:1")
