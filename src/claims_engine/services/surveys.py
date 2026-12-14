"""Customer satisfaction surveys after payout (SPEC §37).

Three days after a claim is paid the policyholder gets one e-mail with a 0-10 question.
Answers feed the NPS report per tenant and per adjuster.
"""
from __future__ import annotations

import hashlib
from datetime import timedelta

import pandas as pd
from sqlalchemy import Connection, select, text
from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..core.errors import Conflict, NotFound
from ..core.timeutils import utcnow
from ..integrations.email import send_email
from ..models.claim import Claim, ClaimStatus
from ..models.survey import SurveyInvite

DELAY = timedelta(days=3)


def survey_token(claim: Claim) -> str:
    return hashlib.sha256(f"{claim.tenant_id}:{claim.id}:{claim.claim_number}".encode()).hexdigest()


def create_invites(session: Session) -> int:
    """Create (and send) invites for claims paid more than three days ago."""
    already = select(SurveyInvite.claim_id)
    claims = session.scalars(
        select(Claim).where(
            Claim.status == ClaimStatus.PAID,
            Claim.decided_at <= utcnow() - DELAY,
            Claim.id.not_in(already),
        )
    ).all()
    portal = get_settings().portal_url
    for claim in claims:
        invite = SurveyInvite(
            tenant_id=claim.tenant_id,
            claim_id=claim.id,
            token=survey_token(claim),
            email=claim.policy.holder_email,
        )
        session.add(invite)
        send_email(
            to=invite.email,
            subject=f"How did we do with claim {claim.claim_number}?",
            body=f"On a scale from 0 to 10, how likely are you to recommend us?\n\n{portal}/survey/{invite.token}",
        )
        invite.sent_at = utcnow()
    session.commit()
    return len(claims)


def answer(session: Session, token: str, score: int, comment: str | None) -> SurveyInvite:
    invite = session.scalars(select(SurveyInvite).where(SurveyInvite.token == token)).first()
    if invite is None:
        raise NotFound("survey not found")
    if not 0 <= score <= 10:
        raise Conflict("score must be between 0 and 10")
    invite.score = score
    invite.comment = comment
    invite.answered_at = utcnow()
    session.commit()
    return invite


NPS_SQL = text(
    """
    SELECT s.score, c.decided_by AS adjuster_id
    FROM survey_invites s JOIN claims c ON c.id = s.claim_id
    WHERE s.tenant_id = :tenant_id AND s.answered_at IS NOT NULL
    """
)


def nps(conn: Connection, tenant_id: int) -> dict[str, object]:
    df = pd.read_sql(NPS_SQL, conn, params={"tenant_id": tenant_id})
    if df.empty:
        return {"nps": None, "responses": 0, "by_adjuster": {}}

    def score(frame: pd.DataFrame) -> float:
        promoters = (frame["score"] >= 9).mean()
        detractors = (frame["score"] <= 7).mean()
        return round((promoters - detractors) * 100, 1)

    by_adjuster = {str(k): score(g) for k, g in df.groupby("adjuster_id")}
    return {"nps": score(df), "responses": int(len(df)), "by_adjuster": by_adjuster}
