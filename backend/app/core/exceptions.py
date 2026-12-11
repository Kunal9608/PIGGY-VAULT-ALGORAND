"""Safe domain exceptions that never expose internal stack traces or database errors."""
from __future__ import annotations

from typing import Any, Optional


class AppError(Exception):
    def __init__(
        self,
        message: str,
        code: str = "APP_ERROR",
        status_code: int = 400,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}


class AuthenticationError(AppError):
    def __init__(self, message: str = "Authentication required.", code: str = "UNAUTHORIZED") -> None:
        super().__init__(message=message, code=code, status_code=401)


class ForbiddenError(AppError):
    def __init__(self, message: str = "Access denied.", code: str = "FORBIDDEN") -> None:
        super().__init__(message=message, code=code, status_code=403)


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found.", code: str = "NOT_FOUND") -> None:
        super().__init__(message=message, code=code, status_code=404)


class ConflictError(AppError):
    def __init__(self, message: str = "Conflict detected.", code: str = "CONFLICT") -> None:
        super().__init__(message=message, code=code, status_code=409)


class RateLimitError(AppError):
    def __init__(self, message: str = "Too many requests. Please wait.", retry_after: int = 60) -> None:
        super().__init__(
            message=message,
            code="RATE_LIMITED",
            status_code=429,
            details={"retry_after_seconds": retry_after},
        )


class ValidationError(AppError):
    def __init__(self, message: str = "Invalid input.", code: str = "VALIDATION_ERROR") -> None:
        super().__init__(message=message, code=code, status_code=422)


class ServiceUnavailableError(AppError):
    def __init__(self, message: str = "Service temporarily unavailable.", code: str = "SERVICE_UNAVAILABLE") -> None:
        super().__init__(message=message, code=code, status_code=503)
