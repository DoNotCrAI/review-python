from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ...schemas.policy import PolicyOut, PolicyUpdate
from ...services import policy_service
from ...services.claim_service import Actor
from ..deps import get_current_actor, get_db, require_role

router = APIRouter(prefix="/policies", tags=["policies"])


@router.get("/{policy_number}", response_model=PolicyOut)
def get_policy(
    policy_number: str,
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> PolicyOut:
    return PolicyOut.model_validate(
        policy_service.get_policy_snapshot(db, actor.tenant_id, policy_number)
    )


@router.patch("/{policy_number}", response_model=PolicyOut)
def update_policy(
    policy_number: str,
    body: PolicyUpdate,
    actor: Actor = Depends(require_role("underwriter")),
    db: Session = Depends(get_db),
) -> PolicyOut:
    policy = policy_service.update_policy(db, actor.tenant_id, policy_number, body, actor.label)
    return PolicyOut.model_validate(policy)
