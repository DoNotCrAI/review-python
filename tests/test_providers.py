from __future__ import annotations

import pytest

from claims_engine.core.geo import bounding_box, haversine_km, validate_coordinates
from claims_engine.services.provider_service import generate_api_key, hash_api_key


def test_distance_to_self_is_zero() -> None:
    assert haversine_km(52.37, 4.89, 52.37, 4.89) == 0.0


def test_distance_is_symmetric() -> None:
    a = haversine_km(52.37, 4.89, 51.92, 4.48)
    b = haversine_km(51.92, 4.48, 52.37, 4.89)
    assert a == pytest.approx(b)


def test_distance_positive() -> None:
    assert haversine_km(40.71, -74.0, 40.73, -73.99) > 0


def test_bounding_box_contains_center() -> None:
    box = bounding_box(48.85, 2.35, 10)
    assert box.min_lat < 48.85 < box.max_lat
    assert box.min_lon < 2.35 < box.max_lon


def test_invalid_coordinates() -> None:
    with pytest.raises(ValueError):
        validate_coordinates(91, 0)


def test_api_key_format() -> None:
    key, prefix, key_hash = generate_api_key()
    assert key.startswith("pk_")
    assert len(key) == 43
    assert prefix == key[3:11]
    assert key_hash == hash_api_key(key)
