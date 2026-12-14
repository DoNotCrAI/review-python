"""Scoped API keys for tenant integrations (``X-Api-Key: ck_<prefix>_<secret>``)."""
from __future__ import annotations

import hashlib
import secrets
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.session import get_session
from ..models.api_key import ApiKey
from .timeutils import utcnow

SCOPES = frozenset(
    {"claims:read", "claims:write", "policies:read", "policies:write", "payments:read", "reports:read"}
)


@dataclass(frozen=True)
class ApiPrincipal:
    key_id: int
    tenant_id: int
    scopes: tuple[str, ...]

    @property
    def label(self) -> str:
        return f"apikey:{self.key_id}"


def new_key() -> tuple[str, str, str]:
    prefix = secrets.token_hex(4)
    secret = secrets.token_urlsafe(32)
    key = f"ck_{prefix}_{secret}"
    return key, prefix, hashlib.sha256(key.encode()).hexdigest()


def _db():
    yield from get_session()


def get_api_principal(x_api_key: str = Header(default=""), db: Session = Depends(_db)) -> ApiPrincipal:
    parts = x_api_key.split("_")
    if len(parts) < 3 or parts[0] != "ck":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing api key")
    key = db.scalars(select(ApiKey).where(ApiKey.prefix == parts[1])).first()
    if key is None or key.key_hash != hashlib.sha256(x_api_key.encode()).hexdigest():
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid api key")
    if key.revoked_at is not None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "api key revoked")
    key.last_used_at = utcnow()
    db.commit()
    return ApiPrincipal(key_id=key.id, tenant_id=key.tenant_id, scopes=tuple(key.scopes))


def has_scope(granted: tuple[str, ...], required: str) -> bool:
    resource = required.split(":")[0]
    return any(scope == required or scope.startswith(resource) for scope in granted)


def require_scope(required: str) -> Callable[[ApiPrincipal], ApiPrincipal]:
    def dependency(principal: ApiPrincipal = Depends(get_api_principal)) -> ApiPrincipal:
        if not has_scope(principal.scopes, required):
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"requires scope {required}")
        return principal

    return dependency
