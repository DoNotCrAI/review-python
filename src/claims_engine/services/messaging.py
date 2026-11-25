"""Claim conversations between policyholders, adjusters and assigned providers (SPEC §15)."""
from __future__ import annotations

from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..core.errors import Forbidden, NotFound
from ..core.logging import get_logger
from ..core.timeutils import utcnow
from ..integrations.email import send_email
from ..integrations.templates import render_new_message
from ..models.claim import Claim
from ..models.message import AuthorKind, ClaimMessage
from ..models.user import User
from ..repositories.messages import MessageRepository
from .claim_access import is_staff
from .claim_service import Actor

logger = get_logger(__name__)


def post_message(session: Session, actor: Actor, claim: Claim, body: str, internal: bool) -> ClaimMessage:
    staff = is_staff(actor)
    if internal and not staff:
        raise Forbidden("only staff can write internal notes")

    user = session.get(User, actor.user_id)
    author_name = user.email if user else actor.label
    message = ClaimMessage(
        tenant_id=claim.tenant_id,
        claim_id=claim.id,
        author_kind=AuthorKind.STAFF if staff else AuthorKind.POLICYHOLDER,
        author_ref=actor.label,
        author_name=author_name,
        body=body,
        internal=internal,
    )
    MessageRepository(session).add(message)
    session.commit()

    if staff and not internal:
        _email_policyholder(claim, message)
    return message


def _email_policyholder(claim: Claim, message: ClaimMessage) -> None:
    settings = get_settings()
    policy = claim.policy
    html = render_new_message(
        recipient_name=policy.holder_name,
        claim_number=claim.claim_number,
        claim_id=claim.id,
        author_name=message.author_name,
        body=message.body,
        portal_url=settings.portal_url,
    )
    try:
        send_email(
            to=policy.holder_email,
            subject=f"New message about claim {claim.claim_number}",
            body=message.body,
            html=html,
        )
    except Exception:
        logger.exception("message_email_failed", claim_id=claim.id, message_id=message.id)


def mark_read(session: Session, actor: Actor, message_id: int) -> ClaimMessage:
    message = MessageRepository(session).get(message_id)
    if message is None:
        raise NotFound(f"message {message_id} not found")
    if message.read_at is None:
        message.read_at = utcnow()
        session.commit()
    return message
