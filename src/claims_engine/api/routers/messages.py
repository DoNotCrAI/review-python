"""Claim conversation endpoints (SPEC §15)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from ...repositories.messages import MessageRepository
from ...schemas.message import MessageIn, MessageOut
from ...services import messaging
from ...services.claim_access import visible_claim
from ...services.claim_service import Actor
from ..deps import get_current_actor, get_db

router = APIRouter(tags=["messages"])


@router.get("/claims/{claim_id}/messages", response_model=list[MessageOut])
def list_messages(
    claim_id: int,
    include_internal: bool = Query(default=False, description="staff view: include internal notes"),
    q: str | None = Query(default=None, max_length=200),
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> list[MessageOut]:
    claim = visible_claim(db, actor, claim_id)
    messages = MessageRepository(db).for_claim(claim.id, include_internal=include_internal, query=q)
    return [MessageOut.model_validate(m) for m in messages]


@router.post(
    "/claims/{claim_id}/messages", response_model=MessageOut, status_code=status.HTTP_201_CREATED
)
def post_message(
    claim_id: int,
    body: MessageIn,
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> MessageOut:
    claim = visible_claim(db, actor, claim_id)
    return MessageOut.model_validate(messaging.post_message(db, actor, claim, body.body, body.internal))


@router.post("/messages/{message_id}/read", response_model=MessageOut)
def mark_read(
    message_id: int,
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> MessageOut:
    return MessageOut.model_validate(messaging.mark_read(db, actor, message_id))
