"""Client for the payment provider's transfer API.

The provider deduplicates transfers by the ``Idempotency-Key`` header for 30 days, so
retrying a request with the same key is always safe.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

import httpx

from ..core.config import get_settings
from ..core.currency import to_minor_units
from ..core.errors import PaymentError, TransientProviderError


@dataclass(frozen=True)
class ProviderResult:
    reference: str
    status: str


class PaymentProviderClient:
    def __init__(self, base_url: str, api_key: str, timeout_s: float) -> None:
        self._client = httpx.Client(
            base_url=base_url,
            timeout=timeout_s,
            headers={"Authorization": f"Bearer {api_key}"},
        )

    def send(self, *, amount: Decimal, currency: str, account: str, reference: str) -> ProviderResult:
        payload = {
            "amount_minor": to_minor_units(amount, currency),
            "currency": currency,
            "account": account,
            "reference": reference,
        }
        try:
            response = self._client.post(
                "/v2/transfers", json=payload, headers={"Idempotency-Key": reference}
            )
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            raise TransientProviderError(str(exc)) from exc

        if response.status_code >= 500 or response.status_code == 429:
            raise TransientProviderError(f"provider returned {response.status_code}")
        if response.status_code >= 400:
            raise PaymentError(f"provider rejected transfer: {response.status_code}")
        data = response.json()
        return ProviderResult(reference=data["id"], status=data["status"])

    def close(self) -> None:
        self._client.close()


def default_client() -> PaymentProviderClient:
    settings = get_settings()
    return PaymentProviderClient(
        base_url=settings.payment_provider_url,
        api_key=settings.payment_provider_key.get_secret_value(),
        timeout_s=settings.payment_provider_timeout_s,
    )
