"""FastAPI dependencies: database session, authentication, roles."""
from __future__ import annotations

from collections.abc import Callable, Iterator

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from ..core.security import TokenError, decode_token, verify_internal_api_key
from ..db.session import get_session
from ..services.claim_service import Actor


def get_db() -> Iterator[Session]:
    yield from get_session()


def get_current_actor(authorization: str = Header(default="")) -> Actor:
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing bearer token")
    try:
        claims = decode_token(token)
    except TokenError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token") from exc
    return Actor(
        user_id=int(claims["sub"]),
        tenant_id=int(claims["tid"]),
        roles=tuple(claims.get("roles", [])),
    )


def require_role(role: str) -> Callable[[Actor], Actor]:
    def dependency(actor: Actor = Depends(get_current_actor)) -> Actor:
        if role not in actor.roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"requires role {role}")
        return actor

    return dependency


def require_internal_key(x_api_key: str = Header(default="")) -> None:
    if not x_api_key or not verify_internal_api_key(x_api_key):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid api key")
