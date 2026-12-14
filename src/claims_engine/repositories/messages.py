from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.message import ClaimMessage


class MessageRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, message: ClaimMessage) -> None:
        self.session.add(message)

    def get(self, message_id: int) -> ClaimMessage | None:
        return self.session.get(ClaimMessage, message_id)

    def for_claim(
        self, claim_id: int, *, include_internal: bool, query: str | None = None
    ) -> Sequence[ClaimMessage]:
        stmt = select(ClaimMessage).where(ClaimMessage.claim_id == claim_id)
        if not include_internal:
            stmt = stmt.where(ClaimMessage.internal.is_(False))
        if query:
            stmt = stmt.where(ClaimMessage.body.ilike(f"%{query}%"))
        return self.session.scalars(stmt.order_by(ClaimMessage.created_at)).all()

    def unread_count(self, claim_id: int, author_kind_not: str) -> int:
        stmt = select(ClaimMessage.id).where(
            ClaimMessage.claim_id == claim_id,
            ClaimMessage.read_at.is_(None),
            ClaimMessage.author_kind != author_kind_not,
            ClaimMessage.internal.is_(False),
        )
        return len(self.session.scalars(stmt).all())
