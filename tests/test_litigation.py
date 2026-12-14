from __future__ import annotations

from datetime import date

import pytest

from claims_engine.core.errors import Conflict, NotFound
from claims_engine.services import litigation

from .conftest import make_claim


def _hold(session, tenant, claim_id):
    return litigation.place_hold(
        session, tenant.id, claim_id, case_reference="2026-CV-0012", court="District Court",
        opened_on=date(2026, 1, 8), reason="Claimant sued over the rejection", legal_reserve=None,
        actor="user:9", roles=("legal",),
    )


def test_place_and_release(session, tenant, policy) -> None:
    claim = make_claim(tenant, policy)
    session.add(claim)
    session.flush()
    hold = _hold(session, tenant, claim.id)
    assert litigation.active_hold(session, claim.id) is not None
    litigation.release_hold(session, tenant.id, hold.id, "user:9")
    assert litigation.active_hold(session, claim.id) is None


def test_double_hold_rejected(session, tenant, policy) -> None:
    claim = make_claim(tenant, policy)
    session.add(claim)
    session.flush()
    _hold(session, tenant, claim.id)
    with pytest.raises(Conflict):
        _hold(session, tenant, claim.id)


def test_other_tenant_claim(session, tenant, policy) -> None:
    with pytest.raises(NotFound):
        _hold(session, tenant, 999)
