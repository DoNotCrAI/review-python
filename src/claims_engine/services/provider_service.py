"""Repair network: onboarding providers, assigning them to claims, provider responses."""
from __future__ import annotations

import hashlib
import random
import string
from typing import Any

from sqlalchemy.orm import Session

from ..core.errors import Conflict, Forbidden, NotFound
from ..core.timeutils import utcnow
from ..models.claim import Claim, ClaimStatus
from ..models.provider import AssignmentStatus, Provider, ProviderAssignment
from ..repositories.claims import ClaimRepository
from ..repositories.providers import AssignmentRepository, ProviderRepository
from ..schemas.provider import ProviderCreate
from . import audit

API_KEY_ALPHABET = string.ascii_letters + string.digits
ASSIGNABLE_STATUSES = frozenset({ClaimStatus.SUBMITTED, ClaimStatus.UNDER_REVIEW, ClaimStatus.APPROVED})


def generate_api_key() -> tuple[str, str, str]:
    """Return (key, prefix, sha256 hash). Only the hash is stored."""
    key = "pk_" + "".join(random.choices(API_KEY_ALPHABET, k=40))
    return key, key[3:11], hashlib.sha256(key.encode()).hexdigest()


def hash_api_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def onboard_provider(session: Session, tenant_id: int, data: ProviderCreate, actor: str) -> tuple[Provider, str]:
    key, prefix, key_hash = generate_api_key()
    provider = Provider(
        tenant_id=tenant_id,
        name=data.name,
        kind=data.kind,
        email=data.email,
        phone=data.phone,
        address=data.address,
        latitude=data.latitude,
        longitude=data.longitude,
        bank_account=data.bank_account,
        api_key_prefix=prefix,
        api_key_hash=key_hash,
    )
    ProviderRepository(session).add(provider)
    session.flush()
    audit.record(
        session,
        tenant_id=tenant_id,
        entity="provider",
        entity_id=provider.id,
        action="onboarded",
        actor=actor,
        payload={"name": data.name, "kind": data.kind.value},
    )
    session.commit()
    return provider, key


def assign_provider(
    session: Session, tenant_id: int, claim_id: int, provider_id: int, actor_id: int
) -> ProviderAssignment:
    claim = ClaimRepository(session).get_for_update(claim_id, tenant_id=tenant_id)
    if claim is None:
        raise NotFound(f"claim {claim_id} not found")
    if claim.status not in ASSIGNABLE_STATUSES:
        raise Conflict(f"claim {claim.claim_number} is {claim.status.value}")

    provider = ProviderRepository(session).get(provider_id)
    if provider is None or not provider.active:
        raise NotFound(f"provider {provider_id} not found")

    assignment = ProviderAssignment(
        tenant_id=tenant_id,
        claim_id=claim.id,
        provider_id=provider.id,
        status=AssignmentStatus.OFFERED,
        offered_by=actor_id,
    )
    AssignmentRepository(session).add(assignment)
    session.flush()
    audit.record(
        session,
        tenant_id=tenant_id,
        entity="claim",
        entity_id=claim.id,
        action="provider_offered",
        actor=f"user:{actor_id}",
        payload={"provider_id": provider.id, "assignment_id": assignment.id},
    )
    session.commit()
    return assignment


def respond_to_assignment(
    session: Session, provider: Provider, assignment_id: int, accept: bool
) -> ProviderAssignment:
    assignment = AssignmentRepository(session).get(assignment_id)
    if assignment is None:
        raise NotFound(f"assignment {assignment_id} not found")
    if assignment.status is not AssignmentStatus.OFFERED:
        raise Conflict(f"assignment {assignment_id} is already {assignment.status.value}")

    assignment.status = AssignmentStatus.ACCEPTED if accept else AssignmentStatus.DECLINED
    assignment.responded_at = utcnow()
    audit.record(
        session,
        tenant_id=assignment.tenant_id,
        entity="claim",
        entity_id=assignment.claim_id,
        action="provider_accepted" if accept else "provider_declined",
        actor=f"provider:{provider.id}",
        payload={"assignment_id": assignment.id},
    )
    session.commit()
    return assignment


def complete_assignment(session: Session, provider: Provider, assignment_id: int) -> ProviderAssignment:
    assignment = AssignmentRepository(session).get(assignment_id)
    if assignment is None or assignment.provider_id != provider.id:
        raise NotFound(f"assignment {assignment_id} not found")
    if assignment.status is not AssignmentStatus.ACCEPTED:
        raise Forbidden("only accepted assignments can be completed")
    assignment.status = AssignmentStatus.COMPLETED
    assignment.completed_at = utcnow()
    session.commit()
    return assignment


def claim_view_for(assignment: ProviderAssignment, claim: Claim) -> dict[str, Any]:
    policy = claim.policy
    return {
        "assignment_id": assignment.id,
        "assignment_status": assignment.status,
        "claim_number": claim.claim_number,
        "claim_status": claim.status,
        "incident_date": claim.incident_date,
        "description": claim.description,
        "holder_name": policy.holder_name,
        "holder_email": policy.holder_email,
        "bank_account": policy.bank_account,
        "policy_number": policy.policy_number,
    }
