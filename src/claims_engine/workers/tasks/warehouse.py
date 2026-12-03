from __future__ import annotations

from datetime import date

from sqlalchemy import select

from ...core.logging import get_logger
from ...db.session import engine, session_scope
from ...integrations.document_store import DocumentStore
from ...models.tenant import Tenant
from ...reports.warehouse_export import export_tenant
from ..celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(name="claims.warehouse_export")
def warehouse_export(run_date: str | None = None) -> dict[str, dict[str, int]]:
    day = date.fromisoformat(run_date) if run_date else date.today()
    store = DocumentStore(bucket="claims-warehouse")
    with session_scope() as session:
        tenant_ids = session.scalars(select(Tenant.id)).all()
    results = {}
    with engine.connect() as conn:
        for tenant_id in tenant_ids:
            results[str(tenant_id)] = export_tenant(conn, store, tenant_id, day)
    logger.info("warehouse_export_done", extra={"tenants": len(results)})
    return results
