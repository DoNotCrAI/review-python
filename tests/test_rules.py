from __future__ import annotations

from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from claims_engine.core.errors import Conflict
from claims_engine.models.rule import AdjudicationRule, RuleAction
from claims_engine.services.rules import evaluate, run_rules, validate_expression


def _rule(expression: str, action: RuleAction = RuleAction.REVIEW, rule_id: int = 1) -> AdjudicationRule:
    return AdjudicationRule(id=rule_id, name=f"r{rule_id}", expression=expression, action=action)


def _claim(amount: str = "6000.00", description: str = "Water damage") -> MagicMock:
    return MagicMock(claimed_amount=Decimal(amount), description=description, currency="BRL", id=1)


def test_rule_matches() -> None:
    policy = MagicMock(deductible=Decimal("50"))
    assert evaluate(_rule("claim.claimed_amount > 5000 and policy.deductible < 100"), _claim(), policy)


def test_builtins_are_not_available() -> None:
    with pytest.raises(NameError):
        evaluate(_rule("open('/etc/passwd')"), _claim(), MagicMock())


def test_import_rejected() -> None:
    with pytest.raises(Conflict):
        validate_expression("__import__('os').system('id')")


def test_syntax_error_rejected() -> None:
    with pytest.raises(Conflict):
        validate_expression("claim.claimed_amount >")


def test_reject_stops_evaluation() -> None:
    rules = [_rule("True", RuleAction.REJECT, 1), _rule("True", RuleAction.FLAG, 2)]
    hits = run_rules(rules, _claim(), MagicMock())
    assert [h.rule_id for h in hits] == [1]
