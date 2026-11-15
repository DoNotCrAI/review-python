"""Small Redis-backed JSON cache."""
from __future__ import annotations

import json
from typing import Any

import redis

from .config import get_settings

_client: redis.Redis | None = None


def get_redis() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis.from_url(get_settings().redis_url, decode_responses=True)
    return _client


def cache_get(key: str) -> Any | None:
    raw = get_redis().get(key)
    return json.loads(raw) if raw else None


def cache_set(key: str, value: Any, ttl_seconds: int = 300) -> None:
    get_redis().set(key, json.dumps(value, default=str), ex=ttl_seconds)


def cache_delete(key: str) -> None:
    get_redis().delete(key)
