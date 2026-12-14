"""Batch fraud scoring of recently filed claims."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from ..core.logging import get_logger
from ..fraud.features import build_features, load_frames
from ..fraud.rules import apply_rules
from ..fraud.scoring import MODEL_VERSION, score
from ..models.claim import Claim

logger = get_logger(__name__)


def score_claims(session: Session, tenant_id: int, since: datetime) -> int:
    claims, payments, bureau = load_frames(session.connection(), tenant_id, since)
    if claims.empty:
        return 0

    features = build_features(claims, payments, bureau)
    ruled = apply_rules(features)
    ruled["score"] = score(ruled)

    updated = 0
    for row in ruled.itertuples(index=False):
        claim = session.get(Claim, int(row.claim_id))
        if claim is None:
            continue
        claim.fraud_score = float(row.score)
        claim.fraud_flags = list(row.flags)
        claim.fraud_model_version = MODEL_VERSION
        updated += 1

    session.commit()
    logger.info("fraud_scored", tenant_id=tenant_id, claims=updated)
    return updated
