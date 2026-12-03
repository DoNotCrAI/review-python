from __future__ import annotations

from claims_engine.models import User
from claims_engine.services import workload

from .conftest import make_claim


def _user(session, tenant, email: str, roles: list[str]) -> User:
    user = User(tenant_id=tenant.id, email=email, password_hash="x", roles=roles)
    session.add(user)
    session.flush()
    return user


def test_least_loaded_adjuster(session, tenant, policy) -> None:
    busy = _user(session, tenant, "busy@example.com", ["adjuster"])
    idle = _user(session, tenant, "idle@example.com", ["adjuster"])
    _user(session, tenant, "uw@example.com", ["underwriter"])
    claim = make_claim(tenant, policy, assigned_to=busy.id)
    session.add(claim)
    session.flush()
    assert workload.least_loaded(session, tenant.id).id == idle.id


def test_assign_picks_least_loaded(session, tenant, policy) -> None:
    adjuster = _user(session, tenant, "adj@example.com", ["adjuster"])
    claim = make_claim(tenant, policy)
    session.add(claim)
    session.flush()
    assigned = workload.assign(session, tenant.id, claim.id, None, "user:1")
    assert assigned.assigned_to == adjuster.id
