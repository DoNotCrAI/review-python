"""Catastrophe events (SPEC §20): declared by CAT managers."""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models.catastrophe import CatastropheEvent
from ...schemas.catastrophe import CatastropheIn, CatastropheOut, TaggingResult
from ...services import catastrophe
from ...services.claim_service import Actor
from ..deps import get_current_actor, get_db, require_role

router = APIRouter(prefix="/catastrophes", tags=["catastrophes"])


@router.post("", response_model=CatastropheOut, status_code=status.HTTP_201_CREATED)
def declare(
    body: CatastropheIn,
    actor: Actor = Depends(require_role("cat_manager")),
    db: Session = Depends(get_db),
) -> CatastropheOut:
    return CatastropheOut.model_validate(catastrophe.declare(db, actor.tenant_id, body, actor.label))


@router.get("", response_model=list[CatastropheOut])
def list_events(
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> list[CatastropheOut]:
    events = db.scalars(
        select(CatastropheEvent)
        .where(CatastropheEvent.tenant_id == actor.tenant_id)
        .order_by(CatastropheEvent.start_date.desc())
    )
    return [CatastropheOut.model_validate(e) for e in events]


@router.post("/{event_id}/tag", response_model=TaggingResult)
def tag(
    event_id: int,
    actor: Actor = Depends(require_role("cat_manager")),
    db: Session = Depends(get_db),
) -> TaggingResult:
    tagged, fast = catastrophe.tag_claims(db, actor.tenant_id, event_id, actor.label)
    return TaggingResult(tagged=tagged, fast_tracked=fast)
