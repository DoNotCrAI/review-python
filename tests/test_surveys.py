from __future__ import annotations

import pandas as pd
import pytest

from claims_engine.core.errors import Conflict
from claims_engine.models.survey import SurveyInvite
from claims_engine.services import surveys

from .conftest import make_claim


def test_token_is_stable(tenant, policy) -> None:
    claim = make_claim(tenant, policy)
    claim.id = 5
    assert surveys.survey_token(claim) == surveys.survey_token(claim)
    assert len(surveys.survey_token(claim)) == 64


def test_answer_out_of_range(session, tenant, policy) -> None:
    claim = make_claim(tenant, policy)
    session.add(claim)
    session.flush()
    session.add(SurveyInvite(tenant_id=tenant.id, claim_id=claim.id, token="t" * 64, email="a@example.com"))
    session.flush()
    with pytest.raises(Conflict):
        surveys.answer(session, "t" * 64, 11, None)


def test_nps(monkeypatch) -> None:
    df = pd.DataFrame({"score": [10, 9, 8, 3], "adjuster_id": [1, 1, 2, 2]})
    monkeypatch.setattr(surveys.pd, "read_sql", lambda *a, **k: df)
    result = surveys.nps(None, 1)
    assert result["responses"] == 4
    assert result["by_adjuster"]["1"] == 100.0
