from __future__ import annotations

from sqlalchemy.orm import Session

from ..core.errors import NotFound
from ..models.policy import Policy
from ..repositories.policies import PolicyRepository
from ..schemas.policy import PolicyUpdate
from . import audit


def get_policy(session: Session, tenant_id: int, policy_number: str) -> Policy:
    policy = PolicyRepository(session).get_by_number(tenant_id, policy_number)
    if policy is None:
        raise NotFound(f"policy {policy_number} not found")
    return policy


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
    return policy
