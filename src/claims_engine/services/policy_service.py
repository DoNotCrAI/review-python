from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from ..core.cache import cache_delete, cache_get, cache_set
from ..core.errors import NotFound
from ..models.policy import Policy
from ..repositories.policies import PolicyRepository
from ..schemas.policy import PolicyOut, PolicyUpdate
from . import audit

# Policies change a few times a year; the portal reads them on every page load.
POLICY_CACHE_TTL_S = 24 * 3600


def _cache_key(tenant_id: int, policy_number: str) -> str:
    return f"policy:{tenant_id}:{policy_number}"


def get_policy(session: Session, tenant_id: int, policy_number: str) -> Policy:
    policy = PolicyRepository(session).get_by_number(tenant_id, policy_number)
    if policy is None:
        raise NotFound(f"policy {policy_number} not found")
    return policy


def get_policy_snapshot(session: Session, tenant_id: int, policy_number: str) -> dict[str, Any]:
    """Read-mostly view of a policy for the portal and for intake pre-checks."""
    key = _cache_key(tenant_id, policy_number)
    cached = cache_get(key)
    if cached is not None:
        return cached
    snapshot = PolicyOut.model_validate(get_policy(session, tenant_id, policy_number)).model_dump(mode="json")
    cache_set(key, snapshot, ttl_seconds=POLICY_CACHE_TTL_S)
    return snapshot


def update_policy(
    session: Session, tenant_id: int, policy_number: str, data: PolicyUpdate, actor: str
) -> Policy:
    policy = get_policy(session, tenant_id, policy_number)
    changes = data.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(policy, field, value)
    audit.record(
        session,
        tenant_id=tenant_id,
        entity="policy",
        entity_id=policy.id,
        action="updated",
        actor=actor,
        payload={k: str(v) for k, v in changes.items()},
    )
    session.commit()
    cache_delete(f"policy:{policy_number}")
    return policy
