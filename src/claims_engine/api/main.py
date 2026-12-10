from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .. import __version__
from ..core.config import get_settings
from ..core.errors import DomainError
from ..core.logging import configure_logging, get_logger
from ..core.ratelimit import RateLimitMiddleware
from .routers import (
    admin,
    api_keys,
    authority,
    attachments,
    audit,
    billing,
    catastrophes,
    auth,
    claims,
    endorsements,
    feature_flags,
    health,
    invoices,
    litigation,
    messages,
    payments,
    policies,
    policy_import,
    privacy,
    providers,
    reconciliation,
    reinsurance,
    report_schedules,
    reports,
    reserves,
    rules,
    salvage,
    sepa,
    sla,
    v2,
    subrogation,
    subscriptions,
    surveys,
    tenant_settings,
    webhooks,
    workload,
)

logger = get_logger(__name__)


def create_app() -> FastAPI:
    configure_logging()
    settings = get_settings()
    app = FastAPI(title="claims-engine", version=__version__)

    app.add_middleware(RateLimitMiddleware)

    # Partner portals run on their own domains; let them call the API from the browser.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(DomainError)
    async def domain_error_handler(_: Request, exc: DomainError) -> JSONResponse:
        if exc.status_code >= 500:
            logger.error("domain_error", code=exc.code, message=exc.message)
        return JSONResponse(
            status_code=exc.status_code, content={"code": exc.code, "message": exc.message}
        )

    @app.exception_handler(ValueError)
    async def value_error_handler(_: Request, exc: ValueError) -> JSONResponse:
        logger.exception("unhandled_value_error")
        return JSONResponse(status_code=500, content={"code": "internal_error", "message": str(exc)})

    for router in (
        health.router,
        auth.router,
        claims.router,
        policies.router,
        payments.router,
        attachments.router,
        reports.router,
        webhooks.router,
        providers.router,
        providers.portal,
        invoices.router,
        reserves.router,
        billing.router,
        messages.router,
        privacy.router,
        policy_import.router,
        sla.router,
        audit.router,
        catastrophes.router,
        reinsurance.router,
        subscriptions.router,
        tenant_settings.router,
        reconciliation.router,
        api_keys.router,
        api_keys.integration,
        workload.router,
        rules.router,
        endorsements.router,
        litigation.router,
        v2.router,
        subrogation.router,
        salvage.router,
        authority.router,
        sepa.router,
        feature_flags.router,
        surveys.router,
        report_schedules.router,
        admin.router,
    ):
        app.include_router(router)
    return app


app = create_app()
