"""Satisfaction surveys (SPEC §37). Answering needs no login: the token is the credential."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from ...services import surveys
from ...services.claim_service import Actor
from ..deps import get_db, require_role

router = APIRouter(tags=["surveys"])


class AnswerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    score: int
    comment: str | None = Field(default=None, max_length=5000)


@router.post("/surveys/{token}")
def answer(token: str, body: AnswerIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    invite = surveys.answer(db, token, body.score, body.comment)
    return {"claim_id": invite.claim_id, "score": invite.score}


@router.get("/reports/nps")
def nps(
    actor: Actor = Depends(require_role("claims_supervisor")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return surveys.nps(db.connection(), actor.tenant_id)
