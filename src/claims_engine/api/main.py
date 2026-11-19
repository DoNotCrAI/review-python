from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .. import __version__
from ..core.config import get_settings
from ..core.errors import DomainError
from ..core.logging import configure_logging, get_logger
from .routers import (
    admin,
    attachments,
    auth,
    claims,
    health,
    payments,
    policies,
    reports,
    webhooks,
)

logger = get_logger(__name__)


def create_app() -> FastAPI:
    configure_logging()
    settings = get_settings()
    app = FastAPI(title="claims-engine", version=__version__)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.exception_handler(DomainError)
    async def domain_error_handler(_: Request, exc: DomainError) -> JSONResponse:
        if exc.status_code >= 500:
            logger.error("domain_error", code=exc.code, message=exc.message)
        return JSONResponse(
            status_code=exc.status_code, content={"code": exc.code, "message": exc.message}
        )

    for router in (
        health.router,
        auth.router,
        claims.router,
        policies.router,
        payments.router,
        attachments.router,
        reports.router,
        webhooks.router,
        admin.router,
    ):
        app.include_router(router)
    return app


app = create_app()
