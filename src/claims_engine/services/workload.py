"""Adjuster workload: assigning claims to adjusters and rebalancing (SPEC §29)."""
from __future__ import annotations

from collections import Counter

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.errors import Conflict, NotFound
from ..models.claim import Claim, ClaimStatus
from ..models.user import User
from . import audit

MAX_OPEN_PER_ADJUSTER = 40


def adjusters(session: Session, tenant_id: int) -> list[User]:
    stmt = select(User).where(
        User.tenant_id == tenant_id,
        User.is_active.is_(True),
        User.roles.contains("adjuster"),
    )
    return list(session.scalars(stmt))


def open_counts(session: Session, tenant_id: int) -> Counter[int]:
    stmt = (
        select(Claim.assigned_to, func.count(Claim.id))
        .where(Claim.tenant_id == tenant_id, Claim.assigned_to.is_not(None), Claim.status != ClaimStatus.CLOSED)
        .group_by(Claim.assigned_to)
    )
    return Counter({user_id: count for user_id, count in session.execute(stmt)})


def least_loaded(session: Session, tenant_id: int) -> User | None:
    counts = open_counts(session, tenant_id)
    candidates = [u for u in adjusters(session, tenant_id) if counts[u.id] < MAX_OPEN_PER_ADJUSTER]
    return min(candidates, key=lambda u: (counts[u.id], u.id), default=None)


def assign(session: Session, tenant_id: int, claim_id: int, user_id: int | None, actor: str) -> Claim:
    claim = session.scalars(
        select(Claim).where(Claim.id == claim_id, Claim.tenant_id == tenant_id).with_for_update()
    ).first()
    if claim is None:
        raise NotFound(f"claim {claim_id} not found")
    if user_id is None:
        adjuster = least_loaded(session, tenant_id)
        if adjuster is None:
            raise Conflict("no adjuster has capacity")
    else:
        adjuster = session.get(User, user_id)
        if adjuster is None or not adjuster.is_active:
            raise NotFound(f"user {user_id} not found")
    previous = claim.assigned_to
    claim.assigned_to = adjuster.id
    audit.record(
        session,
        tenant_id=tenant_id,
        entity="claim",
        entity_id=claim.id,
        action="assigned",
        actor=actor,
        payload={"from": previous, "to": adjuster.id},
    )
    session.commit()
    return claim


def rebalance(session: Session, tenant_id: int, actor: str) -> int:
    """Move claims from adjusters above capacity to the least loaded ones."""
    counts = open_counts(session, tenant_id)
    moved = 0
    for user_id, count in counts.items():
        excess = count - MAX_OPEN_PER_ADJUSTER
        if excess <= 0:
            continue
        claims = session.scalars(
            select(Claim)
            .where(Claim.tenant_id == tenant_id, Claim.assigned_to == user_id, Claim.status != ClaimStatus.CLOSED)
            .order_by(Claim.filed_at.desc())
            .limit(excess)
        ).all()
        for claim in claims:
            target = least_loaded(session, tenant_id)
            if target is None:
                return moved
            claim.assigned_to = target.id
            moved += 1
            session.flush()
    audit.record(
        session, tenant_id=tenant_id, entity="workload", entity_id=0, action="rebalanced", actor=actor,
        payload={"moved": moved},
    )
    session.commit()
    return moved
