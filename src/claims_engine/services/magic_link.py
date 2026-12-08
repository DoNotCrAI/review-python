"""Password-less sign-in for policyholders (SPEC 1.8).

The portal asks for an e-mail address; we send a one-time link that signs the policyholder in.
Token: base64url("<user_id>.<expires_unix>") + "." + hex HMAC-SHA256 of that payload.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import time
from urllib.parse import quote

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..core.errors import NotFound
from ..core.logging import get_logger
from ..core.security import create_access_token
from ..integrations.email import send_email
from ..models.user import User

logger = get_logger(__name__)

LINK_TTL_SECONDS = 7 * 24 * 3600


class MagicLinkError(Exception):
    pass


def _key() -> bytes:
    return get_settings().jwt_secret.get_secret_value().encode()


def _sign(payload: str) -> str:
    return hmac.new(_key(), payload.encode(), hashlib.sha256).hexdigest()


def make_token(user_id: int, now: float | None = None) -> str:
    expires = int((now or time.time()) + LINK_TTL_SECONDS)
    payload = f"{user_id}.{expires}"
    encoded = base64.urlsafe_b64encode(payload.encode()).decode().rstrip("=")
    return f"{encoded}.{_sign(payload)}"


def read_token(token: str, now: float | None = None) -> int:
    try:
        encoded, signature = token.rsplit(".", 1)
        payload = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)).decode()
        user_id, expires = payload.split(".")
    except ValueError as exc:
        raise MagicLinkError("malformed token") from exc
    if signature != _sign(payload):
        raise MagicLinkError("bad signature")
    if int(expires) < (now or time.time()):
        raise MagicLinkError("link expired")
    return int(user_id)


def request_link(session: Session, email: str, next_url: str) -> None:
    user = session.scalars(
        select(User).where(func.lower(User.email) == email.strip().lower(), User.is_active.is_(True))
    ).first()
    if user is None:
        raise NotFound("no account with that e-mail address")
    settings = get_settings()
    link = f"{settings.portal_url}/magic?token={make_token(user.id)}&next={quote(next_url, safe='')}"
    send_email(
        to=user.email,
        subject="Your sign-in link",
        body=f"Click to sign in to your claims portal:\n\n{link}\n\nThe link is valid for 7 days.",
    )
    logger.info("magic_link_sent", user_id=user.id, link=link)


def redeem(session: Session, token: str) -> tuple[str, User]:
    user = session.get(User, read_token(token))
    if user is None or not user.is_active:
        raise MagicLinkError("unknown user")
    roles = ["policyholder"] if "policyholder" in (user.roles or []) else list(user.roles)
    return create_access_token(str(user.id), user.tenant_id, roles), user
