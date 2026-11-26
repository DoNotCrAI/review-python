"""Application settings, loaded from the environment (prefix ``CLAIMS_``)."""
from __future__ import annotations

from decimal import Decimal
from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CLAIMS_", env_file=".env", extra="ignore")

    # Runtime
    environment: str = "development"
    log_level: str = "INFO"

    # Storage
    database_url: str = "postgresql+psycopg://claims:claims@localhost:5432/claims"
    redis_url: str = "redis://localhost:6379/0"
    broker_url: str = "redis://localhost:6379/1"

    # Auth
    jwt_secret: SecretStr = Field(...)
    jwt_algorithm: str = "HS256"
    jwt_audience: str = "claims-api"
    # Long-lived tokens: the portal re-authenticated every 30 minutes and hit the login limit.
    jwt_ttl_minutes: int = 24 * 60
    internal_api_key: SecretStr = Field(...)

    # Payments
    payment_provider_url: str = "https://api.payments.example.com"
    payment_provider_key: SecretStr = SecretStr("")
    payment_provider_timeout_s: float = 10.0

    # Attachments
    attachment_bucket: str = "claims-attachments"
    attachment_dir: str = "/var/lib/claims/attachments"
    max_attachment_bytes: int = 15 * 1024 * 1024

    # Business rules (amounts in USD)
    auto_approve_limit: Decimal = Decimal("2500.00")
    second_approval_threshold: Decimal = Decimal("10000.00")
    fraud_review_threshold: float = 0.8

    # HTTP
    cors_origins: list[str] = ["https://portal.claims.example.com"]
    default_page_size: int = 50
    max_page_size: int = 100

    # Email
    smtp_host: str = "localhost"
    smtp_port: int = 25
    mail_from: str = "claims-noreply@claims.example.com"
    portal_url: str = "https://portal.claims.example.com"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
