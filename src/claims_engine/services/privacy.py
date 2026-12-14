"""Data-subject requests: export and erasure (SPEC §16).

Erasure anonymises personal data. Financial records of paid claims are kept for the statutory
retention period (7 years after the claim is closed) but must no longer identify the person.
"""
from __future__ import annotations

import hashlib
import json
from datetime import timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..core.errors import Conflict, NotFound
from ..core.logging import get_logger
from ..core.timeutils import utcnow
from ..integrations.document_store import DocumentStore
from ..models.attachment import Attachment
from ..models.claim import Claim, ClaimStatus
from ..models.message import ClaimMessage
from ..models.policy import Policy
from ..models.privacy import PrivacyRequest, PrivacyRequestKind, PrivacyRequestStatus
from ..models.user import User
from . import audit

logger = get_logger(__name__)

OPEN_CLAIM_STATUSES = (
    ClaimStatus.SUBMITTED,
    ClaimStatus.UNDER_REVIEW,
    ClaimStatus.PENDING_SECOND_APPROVAL,
    ClaimStatus.APPROVED,
)
EXPORT_LINK_TTL = timedelta(days=7)


def _json_default(value: Any) -> Any:
    if isinstance(value, Decimal):
        return str(value)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if hasattr(value, "value"):
        return value.value
    raise TypeError(type(value).__name__)


def pseudonym(email: str) -> str:
    return "erased-" + hashlib.sha256(email.lower().encode()).hexdigest()[:16]


def create_request(
    session: Session, tenant_id: int, kind: PrivacyRequestKind, subject_email: str, actor: str
) -> PrivacyRequest:
    request = PrivacyRequest(
        tenant_id=tenant_id, kind=kind, subject_email=subject_email.strip().lower(), requested_by=actor
    )
    session.add(request)
    session.flush()
    audit.record(
        session,
        tenant_id=tenant_id,
        entity="privacy_request",
        entity_id=request.id,
        action=f"{kind.value}_requested",
        actor=actor,
        payload={"subject_email": request.subject_email},
    )
    session.commit()
    return request


def collect_subject_data(session: Session, email: str) -> dict[str, Any]:
    policies = session.scalars(select(Policy).where(func.lower(Policy.holder_email) == email)).all()
    policy_ids = [p.id for p in policies]
    claims = session.scalars(select(Claim).where(Claim.policy_id.in_(policy_ids))).all() if policy_ids else []
    claim_ids = [c.id for c in claims]
    messages = (
        session.scalars(select(ClaimMessage).where(ClaimMessage.claim_id.in_(claim_ids))).all()
        if claim_ids
        else []
    )
    attachments = (
        session.scalars(select(Attachment).where(Attachment.claim_id.in_(claim_ids))).all()
        if claim_ids
        else []
    )
    return {
        "subject": email,
        "generated_at": utcnow(),
        "policies": [
            {
                "policy_number": p.policy_number,
                "holder_name": p.holder_name,
                "holder_email": p.holder_email,
                "bank_account": p.bank_account,
                "coverage_start": p.coverage_start,
                "coverage_end": p.coverage_end,
                "status": p.status,
            }
            for p in policies
        ],
        "claims": [
            {
                "claim_number": c.claim_number,
                "status": c.status,
                "incident_date": c.incident_date,
                "description": c.description,
                "claimed_amount": c.claimed_amount,
                "approved_amount": c.approved_amount,
                "currency": c.currency,
                "fraud_score": c.fraud_score,
                "fraud_flags": c.fraud_flags,
            }
            for c in claims
        ],
        "messages": [
            {"claim_id": m.claim_id, "author": m.author_name, "body": m.body, "sent_at": m.created_at}
            for m in messages
        ],
        "attachments": [{"claim_id": a.claim_id, "filename": a.filename} for a in attachments],
    }


def process_export(session: Session, request: PrivacyRequest, store: DocumentStore) -> str:
    data = collect_subject_data(session, request.subject_email)
    key = f"privacy-exports/{request.subject_email}/{request.id}.json"
    store.put(key, json.dumps(data, default=_json_default, indent=2).encode(), "application/json")
    request.status = PrivacyRequestStatus.COMPLETED
    request.result_key = key
    request.completed_at = utcnow()
    session.commit()
    return store.presigned_url(key, expires_s=int(EXPORT_LINK_TTL.total_seconds()))


def process_erasure(session: Session, request: PrivacyRequest) -> None:
    email = request.subject_email
    policies = session.scalars(
        select(Policy).where(
            Policy.tenant_id == request.tenant_id, func.lower(Policy.holder_email) == email
        )
    ).all()
    if not policies:
        raise NotFound("no data for this subject")

    policy_ids = [p.id for p in policies]
    open_claims = session.scalar(
        select(func.count(Claim.id)).where(Claim.policy_id.in_(policy_ids), Claim.status.in_(OPEN_CLAIM_STATUSES))
    )
    if open_claims:
        request.status = PrivacyRequestStatus.REFUSED
        request.refusal_reason = f"{open_claims} open claim(s); erasure possible after closure"
        session.commit()
        raise Conflict(request.refusal_reason)

    alias = pseudonym(email)
    for policy in policies:
        policy.holder_name = alias
        policy.holder_email = f"{alias}@erased.invalid"
        policy.bank_account = ""

    claim_ids = session.scalars(select(Claim.id).where(Claim.policy_id.in_(policy_ids))).all()
    if claim_ids:
        session.execute(
            update(Claim).where(Claim.id.in_(claim_ids)).values(description="[erased]")
        )
        session.execute(
            update(ClaimMessage)
            .where(ClaimMessage.claim_id.in_(claim_ids))
            .values(body="[erased]", author_name=alias)
        )
        session.query(Attachment).filter(Attachment.claim_id.in_(claim_ids)).delete(
            synchronize_session=False
        )

    session.execute(
        update(User).where(func.lower(User.email) == email).values(email=f"{alias}@erased.invalid", is_active=False)
    )

    request.status = PrivacyRequestStatus.COMPLETED
    request.completed_at = utcnow()
    audit.record(
        session,
        tenant_id=request.tenant_id,
        entity="privacy_request",
        entity_id=request.id,
        action="erasure_completed",
        actor="system:privacy",
        payload={"policies": len(policies), "claims": len(claim_ids)},
    )
    session.commit()
    logger.info("erasure_completed", extra={"request_id": request.id, "subject": email})
