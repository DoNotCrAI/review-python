"""Domain errors. The API maps ``status_code`` and ``code`` to the response."""
from __future__ import annotations


class DomainError(Exception):
    status_code = 400
    code = "domain_error"

    def __init__(self, message: str = "", **context: object) -> None:
        super().__init__(message or self.code)
        self.message = message or self.code
        self.context = context


class NotFound(DomainError):
    status_code = 404
    code = "not_found"


class Forbidden(DomainError):
    status_code = 403
    code = "forbidden"


class Conflict(DomainError):
    status_code = 409
    code = "conflict"


class InvalidTransition(Conflict):
    code = "invalid_transition"


class CoverageError(DomainError):
    status_code = 422
    code = "not_covered"


class LimitExceeded(DomainError):
    status_code = 422
    code = "limit_exceeded"


class PaymentError(DomainError):
    status_code = 502
    code = "payment_failed"


class TransientProviderError(PaymentError):
    code = "payment_provider_unavailable"
