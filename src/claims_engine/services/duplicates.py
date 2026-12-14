"""Duplicate-claim detection (SPEC 2.7).

A new claim is a possible duplicate of an earlier claim on the same policy with the same
incident date and a claimed amount within 5 %, filed in the last 30 days.
"""
from __future__ import annotations

import threading
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.logging import get_logger
from ..models.claim import Claim, ClaimStatus

logger = get_logger(__name__)

WINDOW = timedelta(days=30)
TOLERANCE = Decimal("0.05")


def candidates(session: Session, claim: Claim) -> list[Claim]:
    stmt = select(Claim).where(
        Claim.policy_id == claim.policy_id,
        Claim.id != claim.id,
        Claim.incident_date == claim.incident_date,
        Claim.filed_at >= claim.filed_at - WINDOW,
        Claim.status != ClaimStatus.REJECTED,
    )
    return list(session.scalars(stmt))


def is_duplicate(claim: Claim, other: Claim) -> bool:
    if other.currency != claim.currency:
        return False
    larger = max(claim.claimed_amount, other.claimed_amount)
    return abs(claim.claimed_amount - other.claimed_amount) <= larger * TOLERANCE


def flag_duplicates(session: Session, claim: Claim) -> list[int]:
    matches = [other.id for other in candidates(session, claim) if is_duplicate(claim, other)]
    if matches:
        claim.fraud_flags = sorted(set(claim.fraud_flags or []) | {"possible_duplicate"})
        session.commit()
        logger.info("possible_duplicate", claim_id=claim.id, matches=matches)
    return matches


def check_in_background(session: Session, claim: Claim) -> None:
    """Run the check after the response is sent so intake latency does not grow."""
    threading.Thread(target=flag_duplicates, args=(session, claim), daemon=True).start()
