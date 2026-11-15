from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.policy import Policy


class PolicyRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, tenant_id: int, policy_id: int) -> Policy | None:
        stmt = select(Policy).where(Policy.tenant_id == tenant_id, Policy.id == policy_id)
        return self.session.scalars(stmt).first()

    def get_for_update(self, tenant_id: int, policy_id: int) -> Policy | None:
        stmt = (
            select(Policy)
            .where(Policy.tenant_id == tenant_id, Policy.id == policy_id)
            .with_for_update()
        )
        return self.session.scalars(stmt).first()

    def get_by_number(self, tenant_id: int, policy_number: str) -> Policy | None:
        stmt = select(Policy).where(
            Policy.tenant_id == tenant_id, Policy.policy_number == policy_number
        )
        return self.session.scalars(stmt).first()
