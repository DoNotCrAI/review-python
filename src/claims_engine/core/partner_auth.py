"""Authentication for repair-network providers (``X-Provider-Key`` header)."""
from __future__ import annotations

import hmac

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from ..db.session import get_session
from ..models.provider import Provider
from ..repositories.providers import ProviderRepository


def _db():
    yield from get_session()


def get_current_provider(
    x_provider_key: str = Header(default=""),
    db: Session = Depends(_db),
) -> Provider:
    from ..services.provider_service import hash_api_key

    if not x_provider_key.startswith("pk_") or len(x_provider_key) < 20:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing provider key")
    provider = ProviderRepository(db).get_by_key_prefix(x_provider_key[3:11])
    if provider is None or provider.api_key_hash is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid provider key")
    if not hmac.compare_digest(provider.api_key_hash, hash_api_key(x_provider_key)):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid provider key")
    return provider
