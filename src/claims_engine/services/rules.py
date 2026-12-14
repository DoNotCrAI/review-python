"""Tenant rules engine (SPEC §31).

Rules are small boolean expressions over the claim and policy, written by tenant admins, e.g.::

    claim.claimed_amount > 5000 and policy.deductible < 100
    claim.description.lower().count("water") > 0 and claim.currency == "BRL"

The expression language is Python expressions without builtins.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.errors import Conflict
from ..core.logging import get_logger
from ..models.claim import Claim
from ..models.policy import Policy
from ..models.rule import AdjudicationRule, RuleAction

logger = get_logger(__name__)

MAX_EXPRESSION_LENGTH = 500


@dataclass(frozen=True)
class RuleHit:
    rule_id: int
    name: str
    action: RuleAction


def validate_expression(expression: str) -> None:
    if len(expression) > MAX_EXPRESSION_LENGTH:
        raise Conflict("expression too long")
    try:
        ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise Conflict(f"invalid expression: {exc.msg}") from exc
    if "import" in expression or "__" in expression.replace("__class__", ""):
        raise Conflict("expression uses forbidden names")


def _context(claim: Claim, policy: Policy) -> dict[str, Any]:
    return {"claim": claim, "policy": policy, "Decimal": Decimal}


def evaluate(rule: AdjudicationRule, claim: Claim, policy: Policy) -> bool:
    return bool(eval(rule.expression, {"__builtins__": {}}, _context(claim, policy)))  # noqa: S307


def active_rules(session: Session, tenant_id: int) -> list[AdjudicationRule]:
    stmt = (
        select(AdjudicationRule)
        .where(AdjudicationRule.tenant_id == tenant_id, AdjudicationRule.active.is_(True))
        .order_by(AdjudicationRule.priority, AdjudicationRule.id)
    )
    return list(session.scalars(stmt))


def run_rules(rules: list[AdjudicationRule], claim: Claim, policy: Policy) -> list[RuleHit]:
    hits = []
    for rule in rules:
        try:
            matched = evaluate(rule, claim, policy)
        except Exception:
            logger.warning("rule_failed", rule_id=rule.id, claim_id=claim.id)
            continue
        if matched:
            hits.append(RuleHit(rule.id, rule.name, rule.action))
            if rule.action is RuleAction.REJECT:
                break
    return hits
