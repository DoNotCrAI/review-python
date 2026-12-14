from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ..core.geo import bounding_box, haversine_km
from ..models.provider import Provider, ProviderAssignment, ProviderKind


class ProviderRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, provider: Provider) -> None:
        self.session.add(provider)

    def get(self, provider_id: int) -> Provider | None:
        return self.session.get(Provider, provider_id)

    def get_by_key_prefix(self, prefix: str) -> Provider | None:
        stmt = select(Provider).where(Provider.api_key_prefix == prefix, Provider.active.is_(True))
        return self.session.scalars(stmt).first()

    def search_nearby(
        self,
        tenant_id: int,
        *,
        lat: float,
        lon: float,
        radius_km: float,
        kind: ProviderKind | None = None,
        limit: int = 20,
    ) -> list[tuple[Provider, float]]:
        box = bounding_box(lat, lon, radius_km)
        stmt = select(Provider).where(
            Provider.tenant_id == tenant_id,
            Provider.active.is_(True),
            Provider.latitude.between(box.min_lat, box.max_lat),
            Provider.longitude.between(box.min_lon, box.max_lon),
        )
        if kind is not None:
            stmt = stmt.where(Provider.kind == kind)

        results: list[tuple[Provider, float]] = []
        for provider in self.session.scalars(stmt):
            distance = haversine_km(lat, lon, provider.latitude, provider.longitude)
            if distance <= radius_km:
                results.append((provider, distance))
        results.sort(key=lambda item: (item[1], -item[0].rating))
        return results[:limit]


class AssignmentRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, assignment: ProviderAssignment) -> None:
        self.session.add(assignment)

    def get(self, assignment_id: int) -> ProviderAssignment | None:
        stmt = (
            select(ProviderAssignment)
            .where(ProviderAssignment.id == assignment_id)
            .options(joinedload(ProviderAssignment.claim), joinedload(ProviderAssignment.provider))
        )
        return self.session.scalars(stmt).first()

    def for_provider(self, provider_id: int) -> Sequence[ProviderAssignment]:
        stmt = (
            select(ProviderAssignment)
            .where(ProviderAssignment.provider_id == provider_id)
            .options(joinedload(ProviderAssignment.claim))
            .order_by(ProviderAssignment.created_at.desc())
        )
        return self.session.scalars(stmt).unique().all()

    def for_claim(self, tenant_id: int, claim_id: int) -> Sequence[ProviderAssignment]:
        stmt = select(ProviderAssignment).where(
            ProviderAssignment.tenant_id == tenant_id, ProviderAssignment.claim_id == claim_id
        )
        return self.session.scalars(stmt).all()
