"""API key management and the integration API (SPEC §26)."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...core.api_keys import SCOPES, ApiPrincipal, new_key, require_scope
from ...core.errors import NotFound
from ...core.timeutils import utcnow
from ...models.api_key import ApiKey
from ...models.claim import Claim
from ...models.message import AuthorKind, ClaimMessage
from ...schemas.claim import ClaimOut
from ...services import audit
from ...services.claim_service import Actor
from ..deps import get_db, require_role
from .claims import to_out

router = APIRouter(tags=["integrations"])


class ApiKeyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=3, max_length=200)
    scopes: list[str] = Field(min_length=1)
    expires_at: datetime | None = None

    @field_validator("scopes")
    @classmethod
    def known_scopes(cls, value: list[str]) -> list[str]:
        unknown = set(value) - SCOPES
        if unknown:
            raise ValueError(f"unknown scopes: {', '.join(sorted(unknown))}")
        return sorted(set(value))


class ApiKeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    prefix: str
    scopes: list[str]
    expires_at: datetime | None
    revoked_at: datetime | None
    last_used_at: datetime | None


class ApiKeyCreated(ApiKeyOut):
    key: str


class NoteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str = Field(min_length=1, max_length=5000)


@router.post("/api-keys", response_model=ApiKeyCreated, status_code=status.HTTP_201_CREATED)
def create_key(
    body: ApiKeyIn,
    actor: Actor = Depends(require_role("tenant_admin")),
    db: Session = Depends(get_db),
) -> ApiKeyCreated:
    key, prefix, key_hash = new_key()
    row = ApiKey(
        tenant_id=actor.tenant_id,
        name=body.name,
        prefix=prefix,
        key_hash=key_hash,
        scopes=body.scopes,
        created_by=actor.label,
        expires_at=body.expires_at,
    )
    db.add(row)
    db.flush()
    audit.record(
        db,
        tenant_id=actor.tenant_id,
        entity="api_key",
        entity_id=row.id,
        action="created",
        actor=actor.label,
        payload={"name": body.name, "scopes": body.scopes, "key": key},
    )
    db.commit()
    return ApiKeyCreated(**ApiKeyOut.model_validate(row).model_dump(), key=key)


@router.get("/api-keys", response_model=list[ApiKeyOut])
def list_keys(
    actor: Actor = Depends(require_role("tenant_admin")),
    db: Session = Depends(get_db),
) -> list[ApiKeyOut]:
    rows = db.scalars(select(ApiKey).where(ApiKey.tenant_id == actor.tenant_id))
    return [ApiKeyOut.model_validate(r) for r in rows]


@router.delete("/api-keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_key(
    key_id: int,
    actor: Actor = Depends(require_role("tenant_admin")),
    db: Session = Depends(get_db),
) -> None:
    row = db.get(ApiKey, key_id)
    if row is None or row.tenant_id != actor.tenant_id:
        raise NotFound(f"api key {key_id} not found")
    row.revoked_at = utcnow()
    db.commit()


# ------------------------------------------------------------- integration API

integration = APIRouter(prefix="/integration/v1", tags=["integrations"])


def _claim(db: Session, tenant_id: int, claim_number: str) -> Claim:
    claim = db.scalars(
        select(Claim).where(Claim.tenant_id == tenant_id, Claim.claim_number == claim_number)
    ).first()
    if claim is None:
        raise NotFound(f"claim {claim_number} not found")
    return claim


@integration.get("/claims/{claim_number}", response_model=ClaimOut)
def get_claim(
    claim_number: str,
    principal: ApiPrincipal = Depends(require_scope("claims:read")),
    db: Session = Depends(get_db),
) -> ClaimOut:
    return to_out(_claim(db, principal.tenant_id, claim_number))


@integration.post("/claims/{claim_number}/notes", status_code=status.HTTP_201_CREATED)
def add_note(
    claim_number: str,
    body: NoteIn,
    principal: ApiPrincipal = Depends(require_scope("claims:write")),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    claim = _claim(db, principal.tenant_id, claim_number)
    message = ClaimMessage(
        tenant_id=principal.tenant_id,
        claim_id=claim.id,
        author_kind=AuthorKind.SYSTEM,
        author_ref=principal.label,
        author_name="integration",
        body=body.body,
        internal=True,
    )
    db.add(message)
    db.commit()
    return {"message_id": message.id}
