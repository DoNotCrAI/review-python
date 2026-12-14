"""Support impersonation (SPEC §27): support engineers act as a user to reproduce issues."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.errors import Forbidden, NotFound
from ..core.logging import get_logger
from ..core.security import create_access_token
from ..models.user import User

logger = get_logger(__name__)

# Roles that can move money or change data on their own are never impersonated read-write.
SENSITIVE_ROLES = frozenset({"finance", "tenant_admin", "privacy_officer", "compliance"})


def impersonation_token(session: Session, user_email: str, support_engineer: str, reason: str) -> tuple[User, str]:
    user = session.scalars(
        select(User).where(func.lower(User.email) == user_email.strip().lower(), User.is_active.is_(True))
    ).first()
    if user is None:
        raise NotFound("user not found")
    roles = [r for r in (user.roles or []) if r not in SENSITIVE_ROLES]
    if not roles:
        raise Forbidden("user has only sensitive roles")
    token = create_access_token(str(user.id), user.tenant_id, roles)
    logger.info(
        "impersonation_started",
        user_id=user.id,
        tenant_id=user.tenant_id,
        support_engineer=support_engineer,
        reason=reason,
    )
    return user, token
