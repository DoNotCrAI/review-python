"""Approval authority matrix (SPEC 3.8)."""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.errors import Conflict, Forbidden
from ..models.authority import ApprovalAuthority
from . import audit

ROLES_WITH_AUTHORITY = frozenset({"adjuster", "senior_adjuster", "claims_supervisor", "claims_director"})

_cache: dict[int, list[ApprovalAuthority]] = {}


def authorities(session: Session, tenant_id: int) -> list[ApprovalAuthority]:
    if tenant_id not in _cache:
        _cache[tenant_id] = list(
            session.scalars(select(ApprovalAuthority).where(ApprovalAuthority.tenant_id == tenant_id))
        )
    return _cache[tenant_id]


def authority_for(session: Session, tenant_id: int, roles: tuple[str, ...]) -> Decimal | None:
    """The highest limit among the actor's roles; None when the tenant has no matrix."""
    rows = authorities(session, tenant_id)
    if not rows:
        return None
    limits = [row.max_amount for row in rows if row.role in roles]
    return max(limits, default=Decimal("0"))


def check_authority(session: Session, tenant_id: int, roles: tuple[str, ...], amount: Decimal) -> None:
    limit = authority_for(session, tenant_id, roles)
    if limit is not None and amount > limit:
        raise Forbidden(f"amount exceeds your approval authority of {limit}")


def set_authority(
    session: Session, tenant_id: int, role: str, max_amount: Decimal, currency: str, actor: str
) -> ApprovalAuthority:
    if role not in ROLES_WITH_AUTHORITY:
        raise Conflict(f"role {role} cannot hold approval authority")
    row = session.scalars(
        select(ApprovalAuthority).where(ApprovalAuthority.tenant_id == tenant_id, ApprovalAuthority.role == role)
    ).first()
    old = str(row.max_amount) if row else None
    if row is None:
        row = ApprovalAuthority(tenant_id=tenant_id, role=role, currency=currency, max_amount=max_amount)
        session.add(row)
    else:
        row.max_amount = max_amount
        row.currency = currency
    session.flush()
    audit.record(
        session, tenant_id=tenant_id, entity="authority", entity_id=row.id, action="set", actor=actor,
        payload={"role": role, "old": old, "new": str(max_amount), "currency": currency},
    )
    session.commit()
    _cache.pop(tenant_id, None)
    return row
