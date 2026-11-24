"""Repair network endpoints for adjusters, and the provider portal."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from ...core.errors import NotFound
from ...core.partner_auth import get_current_provider
from ...models.provider import Provider, ProviderKind
from ...repositories.providers import AssignmentRepository, ProviderRepository
from ...schemas.provider import (
    AssignmentCreate,
    AssignmentOut,
    ProviderClaimView,
    ProviderCreate,
    ProviderCreated,
    ProviderOut,
)
from ...services import provider_service
from ...services.claim_service import Actor
from ..deps import get_current_actor, get_db, require_role

router = APIRouter(tags=["providers"])


@router.post("/providers", response_model=ProviderCreated, status_code=status.HTTP_201_CREATED)
def onboard(
    body: ProviderCreate,
    actor: Actor = Depends(require_role("network_manager")),
    db: Session = Depends(get_db),
) -> ProviderCreated:
    provider, key = provider_service.onboard_provider(db, actor.tenant_id, body, actor.label)
    return ProviderCreated(**ProviderOut.model_validate(provider).model_dump(), api_key=key)


@router.get("/providers/nearby", response_model=list[ProviderOut])
def nearby(
    lat: float = Query(ge=-90, le=90),
    lon: float = Query(ge=-180, le=180),
    radius_km: float = Query(default=25.0, gt=0),
    kind: ProviderKind | None = None,
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> list[ProviderOut]:
    results = ProviderRepository(db).search_nearby(
        actor.tenant_id, lat=lat, lon=lon, radius_km=radius_km, kind=kind
    )
    out = []
    for provider, distance in results:
        item = ProviderOut.model_validate(provider)
        item.distance_km = round(distance, 1)
        out.append(item)
    return out


@router.post(
    "/claims/{claim_id}/assignments",
    response_model=AssignmentOut,
    status_code=status.HTTP_201_CREATED,
)
def assign(
    claim_id: int,
    body: AssignmentCreate,
    actor: Actor = Depends(require_role("adjuster")),
    db: Session = Depends(get_db),
) -> AssignmentOut:
    assignment = provider_service.assign_provider(
        db, actor.tenant_id, claim_id, body.provider_id, actor.user_id
    )
    return AssignmentOut.model_validate(assignment)


@router.get("/claims/{claim_id}/assignments", response_model=list[AssignmentOut])
def list_assignments(
    claim_id: int,
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> list[AssignmentOut]:
    return [
        AssignmentOut.model_validate(a)
        for a in AssignmentRepository(db).for_claim(actor.tenant_id, claim_id)
    ]


# ---------------------------------------------------------------- provider portal

portal = APIRouter(prefix="/provider-portal", tags=["provider-portal"])


@portal.get("/assignments", response_model=list[ProviderClaimView])
def my_assignments(
    provider: Provider = Depends(get_current_provider),
    db: Session = Depends(get_db),
) -> list[ProviderClaimView]:
    return [
        ProviderClaimView.model_validate(provider_service.claim_view_for(a, a.claim))
        for a in AssignmentRepository(db).for_provider(provider.id)
    ]


@portal.post("/assignments/{assignment_id}/accept", response_model=AssignmentOut)
def accept(
    assignment_id: int,
    provider: Provider = Depends(get_current_provider),
    db: Session = Depends(get_db),
) -> AssignmentOut:
    return AssignmentOut.model_validate(
        provider_service.respond_to_assignment(db, provider, assignment_id, accept=True)
    )


@portal.post("/assignments/{assignment_id}/decline", response_model=AssignmentOut)
def decline(
    assignment_id: int,
    provider: Provider = Depends(get_current_provider),
    db: Session = Depends(get_db),
) -> AssignmentOut:
    return AssignmentOut.model_validate(
        provider_service.respond_to_assignment(db, provider, assignment_id, accept=False)
    )


@portal.post("/assignments/{assignment_id}/complete", response_model=AssignmentOut)
def complete(
    assignment_id: int,
    provider: Provider = Depends(get_current_provider),
    db: Session = Depends(get_db),
) -> AssignmentOut:
    try:
        return AssignmentOut.model_validate(
            provider_service.complete_assignment(db, provider, assignment_id)
        )
    except NotFound:
        raise
