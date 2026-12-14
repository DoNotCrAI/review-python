from __future__ import annotations

from datetime import date

from claims_engine.models import User
from claims_engine.models.message import AuthorKind, ClaimMessage
from claims_engine.services import audit
from claims_engine.services.claim_service import Actor
from claims_engine.services.timeline import timeline

from .conftest import make_claim


def _setup(session, tenant, policy):
    claim = make_claim(tenant, policy, incident_date=date(2025, 6, 1))
    session.add(claim)
    session.flush()
    audit.record(session, tenant_id=tenant.id, entity="claim", entity_id=claim.id, action="approved",
                 actor="user:2", payload={})
    audit.record(session, tenant_id=tenant.id, entity="claim", entity_id=claim.id, action="fraud_rescored",
                 actor="system", payload={"score": 0.91})
    session.add(ClaimMessage(tenant_id=tenant.id, claim_id=claim.id, author_kind=AuthorKind.STAFF,
                             author_ref="user:2", author_name="Sam", body="We approved it", internal=False))
    session.flush()
    return claim


def test_staff_sees_everything_in_order(session, tenant, policy) -> None:
    claim = _setup(session, tenant, policy)
    events = timeline(session, Actor(2, tenant.id, ("adjuster",)), claim.id)
    assert events[0].kind == "incident"
    assert {e.summary for e in events} >= {"approved", "fraud_rescored"}
    assert [e.at for e in events] == sorted(e.at for e in events)


def test_policyholder_does_not_see_internal_audit(session, tenant, policy) -> None:
    claim = _setup(session, tenant, policy)
    user = User(tenant_id=tenant.id, email=policy.holder_email, password_hash="x", roles=["policyholder"])
    session.add(user)
    session.flush()
    events = timeline(session, Actor(user.id, tenant.id, ("policyholder",)), claim.id)
    summaries = {e.summary for e in events}
    assert "approved" in summaries
    assert "fraud_rescored" not in summaries
