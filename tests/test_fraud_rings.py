from __future__ import annotations

import pandas as pd

from claims_engine.fraud.rings import find_rings


def test_shared_bank_account_links_two_policies() -> None:
    df = pd.DataFrame(
        {
            "claim_id": [1, 2, 3],
            "tenant_id": [1, 1, 1],
            "policy_id": [10, 20, 30],
            "bank_account": ["NL01", "NL01", "NL99"],
            "email": ["a@x.com", "b@x.com", "c@x.com"],
        }
    )
    assert find_rings(df) == {1: ["shared_bank_account"], 2: ["shared_bank_account"]}


def test_no_links() -> None:
    df = pd.DataFrame(
        {"claim_id": [1], "tenant_id": [1], "policy_id": [10], "bank_account": ["NL01"], "email": ["a@x.com"]}
    )
    assert find_rings(df) == {}
