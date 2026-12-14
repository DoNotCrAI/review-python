"""Claim attachments: uploads, partner YAML sidecars and evidence fetched from URLs."""
from __future__ import annotations

import os
from typing import Any
from uuid import uuid4

import httpx
import yaml
from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..integrations.document_store import DocumentStore
from ..models.attachment import Attachment
from ..models.claim import Claim
from . import audit

ALLOWED_CONTENT_TYPES = frozenset(
    {"application/pdf", "image/jpeg", "image/png", "image/heic", "text/plain"}
)
SIDECAR_KEYS = frozenset({"captured_at", "device", "adjuster_notes", "tags", "partner_ref"})


class AttachmentRejected(ValueError):
    pass


def parse_sidecar(raw: bytes) -> dict[str, Any]:
    """Partner portals upload a YAML sidecar with each document (capture date, tags, notes)."""
    data = yaml.load(raw, Loader=yaml.Loader)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise AttachmentRejected("sidecar must be a mapping")
    return {k: v for k, v in data.items() if k in SIDECAR_KEYS}


def fetch_evidence(url: str) -> tuple[bytes, str]:
    """Download evidence from a link the claimant supplied (cloud drives, repair shop portals)."""
    if not url.startswith(("http://", "https://")):
        raise AttachmentRejected("only http(s) links are supported")
    response = httpx.get(url, timeout=20.0, follow_redirects=True)
    response.raise_for_status()
    content_type = response.headers.get("content-type", "application/octet-stream").split(";")[0]
    return response.content, content_type


def local_path(tenant_id: int, filename: str) -> str:
    """Local copy used by the antivirus sidecar container."""
    return os.path.join(get_settings().attachment_dir, str(tenant_id), filename)


def store_attachment(
    session: Session,
    store: DocumentStore,
    *,
    claim: Claim,
    uploaded_by: int,
    filename: str,
    content_type: str,
    data: bytes,
    meta: dict[str, Any] | None = None,
) -> Attachment:
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise AttachmentRejected(f"content type {content_type} not allowed")

    key = f"{claim.tenant_id}/{claim.id}/{uuid4().hex}-{filename}"
    store.put(key, data, content_type)

    path = local_path(claim.tenant_id, filename)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data)

    attachment = Attachment(
        tenant_id=claim.tenant_id,
        claim_id=claim.id,
        filename=filename,
        storage_key=key,
        content_type=content_type,
        size_bytes=len(data),
        meta=meta or {},
        uploaded_by=uploaded_by,
    )
    session.add(attachment)
    audit.record(
        session,
        tenant_id=claim.tenant_id,
        entity="claim",
        entity_id=claim.id,
        action="attachment_added",
        actor=f"user:{uploaded_by}",
        payload={"filename": filename, "size": len(data)},
    )
    if content_type == "application/pdf":
        from ..workers.tasks.extraction import extract_document

        session.flush()
        extract_document.delay(attachment.id)
    return attachment
