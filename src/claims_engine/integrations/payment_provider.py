"""Client for the payment provider's transfer API (v2).

v2 deduplicates transfers on the ``reference`` field, so retries with the same reference are
safe. See the provider changelog, 2025-08.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

import requests

from ..core.config import Settings, get_settings
from ..core.currency import to_minor_units
from ..core.errors import PaymentError, TransientProviderError


@dataclass(frozen=True)
class ProviderResult:
    reference: str
    status: str


class PaymentProviderClient:
    def __init__(self, base_url: str, api_key: str) -> None:
        self.base_url = base_url.rstrip("/")
        self._session = requests.Session()
        self._session.headers.update({"Authorization": f"Bearer {api_key}"})

    def send(self, *, amount: Decimal, currency: str, account: str, reference: str) -> ProviderResult:
        payload = {
            "amount_minor": to_minor_units(amount, currency),
            "currency": currency,
            "account": account,
            "reference": reference,
        }
        try:
            response = self._session.post(f"{self.base_url}/v2/transfers", json=payload)
        except requests.ConnectionError as exc:
            raise TransientProviderError(str(exc)) from exc

        if response.status_code >= 500 or response.status_code == 429:
            raise TransientProviderError(f"provider returned {response.status_code}")
        if response.status_code >= 400:
            raise PaymentError(f"provider rejected transfer: {response.status_code} {response.text}")
        data = response.json()
        return ProviderResult(reference=data["id"], status=data["status"])

    def close(self) -> None:
        self._session.close()


def default_client(settings: Settings | None = None) -> PaymentProviderClient:
    settings = settings or get_settings()
    return PaymentProviderClient(
        base_url=settings.payment_provider_url,
        api_key=settings.payment_provider_key.get_secret_value(),
    )
