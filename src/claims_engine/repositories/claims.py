"""Claim persistence. Every query is scoped by tenant."""
from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..models.claim import Claim, ClaimStatus


class ClaimRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, tenant_id: int, claim_id: int) -> Claim | None:
        stmt = select(Claim).where(Claim.tenant_id == tenant_id, Claim.id == claim_id)
        return self.session.scalars(stmt).first()

    def get_for_update(self, tenant_id: int, claim_id: int) -> Claim | None:
        stmt = (
            select(Claim)
            .where(Claim.tenant_id == tenant_id, Claim.id == claim_id)
            .with_for_update()
        )
        return self.session.scalars(stmt).first()

    def list(
        self,
        tenant_id: int,
        *,
        status: ClaimStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Sequence[Claim]:
        stmt = (
            select(Claim)
            .where(Claim.tenant_id == tenant_id)
            .options(
                selectinload(Claim.policy),
                selectinload(Claim.payments),
                selectinload(Claim.lines),
            )
            .order_by(Claim.filed_at.desc(), Claim.id.desc())
            .limit(limit)
            .offset(offset)
        )
        if status is not None:
            stmt = stmt.where(Claim.status == status)
        return self.session.scalars(stmt).all()

    def count(self, tenant_id: int, *, status: ClaimStatus | None = None) -> int:
        stmt = select(func.count(Claim.id)).where(Claim.tenant_id == tenant_id)
        if status is not None:
            stmt = stmt.where(Claim.status == status)
        return self.session.scalar(stmt) or 0

    def search(self, tenant_id: int, query: str, limit: int = 20) -> Sequence[Claim]:
        stmt = (
            select(Claim)
            .where(Claim.tenant_id == tenant_id, Claim.description.ilike(f"%{query}%"))
            .options(selectinload(Claim.policy), selectinload(Claim.payments))
            .order_by(Claim.filed_at.desc())
            .limit(limit)
        )
        return self.session.scalars(stmt).all()

    def add(self, claim: Claim) -> None:
        self.session.add(claim)

    def next_claim_number(self, tenant_id: int) -> str:
        count = self.session.scalar(
            select(func.count(Claim.id)).where(Claim.tenant_id == tenant_id)
        ) or 0
        return f"CLM-{tenant_id:04d}-{count + 1:08d}"

    def stuck_in_status(self, status: ClaimStatus, older_than_minutes: int) -> Sequence[Claim]:
        cutoff = func.now() - func.make_interval(0, 0, 0, 0, 0, older_than_minutes)
        stmt = select(Claim).where(Claim.status == status, Claim.updated_at < cutoff)
        return self.session.scalars(stmt).all()
