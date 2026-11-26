from __future__ import annotations

from unittest.mock import MagicMock, patch

from claims_engine.core import ratelimit
from claims_engine.core.ratelimit import Limit, client_id, route_group


def test_route_group() -> None:
    assert route_group("/auth/token") == "auth"
    assert route_group("/claims/1/messages") == "claims"
    assert route_group("/") == "root"


def test_client_id_prefers_forwarded_header() -> None:
    request = MagicMock()
    request.headers = {"x-forwarded-for": "203.0.113.7, 10.0.0.2"}
    assert client_id(request) == "203.0.113.7"


def test_client_id_falls_back_to_peer() -> None:
    request = MagicMock()
    request.headers = {}
    request.client.host = "198.51.100.1"
    assert client_id(request) == "198.51.100.1"


def test_hit_allows_until_limit() -> None:
    redis = MagicMock()
    redis.incr.side_effect = [1, 2, 3]
    with patch.object(ratelimit, "get_redis", return_value=redis):
        results = [ratelimit.hit("k", Limit(requests=2, window_s=60))[0] for _ in range(3)]
    assert results == [True, True, False]
    redis.expire.assert_called_once()
