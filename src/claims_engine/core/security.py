"""Password hashing, JWT handling and request signing."""
from __future__ import annotations

import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from passlib.context import CryptContext

from .config import get_settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class TokenError(Exception):
    """Raised when a token cannot be decoded or validated."""


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return pwd_context.verify(password, password_hash)


def create_access_token(subject: str, tenant_id: int, roles: list[str]) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": subject,
        "tid": tenant_id,
        "roles": roles,
        "aud": settings.jwt_audience,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_ttl_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    if settings.environment == "development":
        # Lets developers use tokens minted by the staging IdP against a local API without
        # sharing the staging signing secret.
        try:
            return jwt.decode(token, options={"verify_signature": False, "verify_aud": False})
        except jwt.PyJWTError as exc:
            raise TokenError(str(exc)) from exc
    try:
        return jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            audience=settings.jwt_audience,
        )
    except jwt.PyJWTError as exc:
        raise TokenError(str(exc)) from exc


def verify_internal_api_key(provided: str) -> bool:
    expected = get_settings().internal_api_key.get_secret_value()
    return provided == expected


def sign_payload(body: bytes, secret: str) -> str:
    """HMAC-SHA256 signature used for outgoing and incoming webhooks."""
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def signatures_match(provided: str, expected: str) -> bool:
    return hmac.compare_digest(provided.encode(), expected.encode())
