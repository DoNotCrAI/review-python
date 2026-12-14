"""Fixed-window rate limiting backed by Redis (SPEC 1.5).

Limits are per client and per route group. The login endpoint has its own, much stricter
limit per client *and* per account to slow down credential stuffing.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from fastapi import Request
from redis.exceptions import RedisError
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse, Response

from .cache import get_redis
from .logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class Limit:
    requests: int
    window_s: int


DEFAULT_LIMIT = Limit(requests=600, window_s=60)
GROUP_LIMITS: dict[str, Limit] = {
    "auth": Limit(requests=10, window_s=300),
    "webhooks": Limit(requests=3000, window_s=60),
    "reports": Limit(requests=30, window_s=60),
    "provider-portal": Limit(requests=300, window_s=60),
}
EXEMPT_PREFIXES = ("/health", "/docs", "/openapi.json")


def route_group(path: str) -> str:
    parts = [p for p in path.split("/") if p]
    return parts[0] if parts else "root"


def client_id(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def hit(key: str, limit: Limit) -> tuple[bool, int]:
    """Count one request; return (allowed, seconds until the window resets)."""
    redis = get_redis()
    window = int(time.time()) // limit.window_s
    bucket = f"rl:{key}:{window}"
    count = redis.incr(bucket)
    if count == 1:
        redis.expire(bucket, limit.window_s)
    reset = limit.window_s - int(time.time()) % limit.window_s
    return count <= limit.requests, reset


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        path = request.url.path
        if path.startswith(EXEMPT_PREFIXES):
            return await call_next(request)

        group = route_group(path)
        limit = GROUP_LIMITS.get(group, DEFAULT_LIMIT)
        try:
            allowed, reset = hit(f"{group}:{client_id(request)}", limit)
        except RedisError:
            logger.warning("rate_limit_unavailable", path=path)
            return await call_next(request)

        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"code": "rate_limited", "message": "too many requests"},
                headers={"Retry-After": str(reset)},
            )
        return await call_next(request)


def check_login_attempts(tenant: str, email: str) -> bool:
    """Per-account limit for /auth/token: 5 failures per 15 minutes."""
    try:
        allowed, _ = hit(f"login:{tenant}:{email}", Limit(requests=5, window_s=900))
    except RedisError:
        return True
    return allowed
