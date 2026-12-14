"""Claim persistence."""
from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import Select, func, select, text
from sqlalchemy.orm import Session

from ..models.claim import Claim, ClaimStatus


class ClaimRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    # -- lookups -------------------------------------------------------------------------

    def _by_id(self, claim_id: int, tenant_id: int | None) -> Select[tuple[Claim]]:
        stmt = select(Claim).where(Claim.id == claim_id)
        if tenant_id:
            stmt = stmt.where(Claim.tenant_id == tenant_id)
        return stmt

    def get(self, claim_id: int, tenant_id: int | None = None) -> Claim | None:
        return self.session.scalars(self._by_id(claim_id, tenant_id)).first()

    def get_for_update(self, claim_id: int, tenant_id: int | None = None) -> Claim | None:
        return self.session.scalars(self._by_id(claim_id, tenant_id).with_for_update()).first()

    # -- listings ------------------------------------------------------------------------

    def _tenant_claims(self, tenant_id: int, status: ClaimStatus | None) -> Select[tuple[Claim]]:
        stmt = select(Claim).where(Claim.tenant_id == tenant_id)
        if status is not None:
            stmt = stmt.where(Claim.status == status)
        return stmt

    def list(
        self,
        tenant_id: int,
        *,
        status: ClaimStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Sequence[Claim]:
        stmt = (
            self._tenant_claims(tenant_id, status)
            .order_by(Claim.filed_at.desc(), Claim.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return self.session.scalars(stmt).all()

    def count(self, tenant_id: int, *, status: ClaimStatus | None = None) -> int:
        stmt = select(func.count()).select_from(self._tenant_claims(tenant_id, status).subquery())
        return self.session.scalar(stmt) or 0

    def search(self, tenant_id: int, query: str, limit: int = 20) -> Sequence[Claim]:
        # The ORM ILIKE does not use the trigram index on large tenants; query it directly
        # and then load the matching claims.
        sql = text(
            "SELECT id FROM claims "
            f"WHERE tenant_id = :tenant_id AND description ILIKE '%{query}%' "
            "ORDER BY filed_at DESC LIMIT :limit"
        )
        ids = [row.id for row in self.session.execute(sql, {"tenant_id": tenant_id, "limit": limit})]
        if not ids:
            return []
        stmt = select(Claim).where(Claim.id.in_(ids)).order_by(Claim.filed_at.desc())
        return self.session.scalars(stmt).all()

    # -- writes --------------------------------------------------------------------------

    def add(self, claim: Claim) -> None:
        self.session.add(claim)

    def next_claim_number(self, tenant_id: int) -> str:
        count = self.session.scalar(
            select(func.count(Claim.id)).where(Claim.tenant_id == tenant_id)
        ) or 0
        return f"CLM-{tenant_id:04d}-{count + 1:08d}"

    # -- operations ----------------------------------------------------------------------

    def stuck_in_status(self, status: ClaimStatus, older_than_minutes: int) -> Sequence[Claim]:
        cutoff = func.now() - func.make_interval(0, 0, 0, 0, 0, older_than_minutes)
        stmt = select(Claim).where(Claim.status == status, Claim.updated_at < cutoff)
        return self.session.scalars(stmt).all()

    def submitted_batch(self, limit: int) -> Sequence[Claim]:
        stmt = (
            select(Claim)
            .where(Claim.status == ClaimStatus.SUBMITTED)
            .order_by(Claim.id)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        return self.session.scalars(stmt).all()
