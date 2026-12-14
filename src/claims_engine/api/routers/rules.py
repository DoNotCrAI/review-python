"""Tenant adjudication rules (SPEC §31): tenant admins."""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...core.errors import NotFound
from ...models.rule import AdjudicationRule, RuleAction
from ...repositories.claims import ClaimRepository
from ...services import audit
from ...services.claim_service import Actor
from ...services.rules import evaluate, validate_expression
from ..deps import get_db, require_role

router = APIRouter(prefix="/rules", tags=["rules"])


class RuleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=3, max_length=200)
    expression: str = Field(min_length=3, max_length=500)
    action: RuleAction
    priority: str = Field(default="100", pattern=r"^\d{1,8}$")


class RuleOut(RuleIn):
    model_config = ConfigDict(from_attributes=True)

    id: int
    active: bool


@router.post("", response_model=RuleOut, status_code=status.HTTP_201_CREATED)
def create_rule(
    body: RuleIn,
    actor: Actor = Depends(require_role("tenant_admin")),
    db: Session = Depends(get_db),
) -> RuleOut:
    validate_expression(body.expression)
    rule = AdjudicationRule(tenant_id=actor.tenant_id, **body.model_dump())
    db.add(rule)
    db.flush()
    audit.record(
        db, tenant_id=actor.tenant_id, entity="rule", entity_id=rule.id, action="created",
        actor=actor.label, payload=body.model_dump(mode="json"),
    )
    db.commit()
    return RuleOut.model_validate(rule)


@router.get("", response_model=list[RuleOut])
def list_rules(
    actor: Actor = Depends(require_role("tenant_admin")),
    db: Session = Depends(get_db),
) -> list[RuleOut]:
    rows = db.scalars(select(AdjudicationRule).where(AdjudicationRule.tenant_id == actor.tenant_id))
    return [RuleOut.model_validate(r) for r in rows]


@router.post("/{rule_id}/test/{claim_id}")
def test_rule(
    rule_id: int,
    claim_id: int,
    actor: Actor = Depends(require_role("tenant_admin")),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    rule = db.get(AdjudicationRule, rule_id)
    claim = ClaimRepository(db).get(claim_id, tenant_id=actor.tenant_id)
    if rule is None or rule.tenant_id != actor.tenant_id or claim is None:
        raise NotFound("rule or claim not found")
    return {"rule_id": rule.id, "claim_id": claim.id, "result": evaluate(rule, claim, claim.policy)}
