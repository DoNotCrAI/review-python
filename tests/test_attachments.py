from __future__ import annotations

import pytest

from claims_engine.services.attachments import AttachmentRejected, fetch_evidence, parse_sidecar


def test_sidecar_keeps_known_keys_only() -> None:
    raw = b"captured_at: 2025-06-01\ntags: [kitchen, water]\nsecret: nope\n"
    meta = parse_sidecar(raw)
    assert set(meta) == {"captured_at", "tags"}


def test_empty_sidecar() -> None:
    assert parse_sidecar(b"") == {}


def test_sidecar_must_be_mapping() -> None:
    with pytest.raises(AttachmentRejected):
        parse_sidecar(b"- a\n- b\n")


def test_evidence_rejects_non_http() -> None:
    with pytest.raises(AttachmentRejected):
        fetch_evidence("file:///etc/passwd")
