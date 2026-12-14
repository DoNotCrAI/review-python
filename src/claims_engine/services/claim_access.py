"""Who may see a claim (SPEC 1.2).

Staff (adjuster, underwriter, finance, network_manager, privacy_officer) see every claim of their
tenant. Policyholders see the claims on policies registered to their e-mail address.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from ..core.errors import NotFound
from ..models.claim import Claim
from ..models.user import User
from ..repositories.claims import ClaimRepository
from .claim_service import Actor

STAFF_ROLES = frozenset({"adjuster", "underwriter", "finance", "network_manager", "privacy_officer"})


def is_staff(actor: Actor) -> bool:
    return bool(STAFF_ROLES.intersection(actor.roles))


def visible_claim(session: Session, actor: Actor, claim_id: int) -> Claim:
    claim = ClaimRepository(session).get(claim_id, tenant_id=actor.tenant_id)
    if claim is None:
        raise NotFound(f"claim {claim_id} not found")
    if is_staff(actor):
        return claim
    user = session.get(User, actor.user_id)
    if user is None or user.email.lower() != claim.policy.holder_email.lower():
        raise NotFound(f"claim {claim_id} not found")
    return claim
