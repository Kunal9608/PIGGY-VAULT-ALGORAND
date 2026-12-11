"""Structured JSON logging with mandatory sensitive-field redaction."""
from __future__ import annotations

import contextvars
import json
import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict

from backend.app.core.config import settings

request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")
correlation_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("correlation_id", default="-")

_SENSITIVE_KEYS = {
    "otp",
    "otp_code",
    "code",
    "token",
    "session_token",
    "csrf_token",
    "authorization",
    "cookie",
    "set-cookie",
    "secret",
    "api_key",
    "brevo_api_key",
    "data_encryption_key",
    "password",
    "mnemonic",
    "private_key",
    "recovery_phrase",
    "database_url",
}

_SENSITIVE_VALUE_PATTERNS = [
    re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE),
    re.compile(r"(piggy_session=)[A-Za-z0-9\-._~+/]+", re.IGNORECASE),
    re.compile(r"(xkeysib-)[A-Za-z0-9\-]+", re.IGNORECASE),
]


def redact_sensitive(data: Any) -> Any:
    if isinstance(data, dict):
        sanitized: Dict[str, Any] = {}
        for k, v in data.items():
            if str(k).lower() in _SENSITIVE_KEYS:
                sanitized[k] = "[REDACTED]"
            else:
                sanitized[k] = redact_sensitive(v)
        return sanitized
    if isinstance(data, list):
        return [redact_sensitive(i) for i in data]
    if isinstance(data, str):
        text = data
        for pattern in _SENSITIVE_VALUE_PATTERNS:
            text = pattern.sub(r"\1[REDACTED]", text)
        return text
    return data


class JsonFormatter(logging.Formatter):
    def __init__(self, service_name: str = "piggyvault-api") -> None:
        super().__init__()
        self.service_name = service_name

    def format(self, record: logging.LogRecord) -> str:
        payload: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "service": self.service_name,
            "logger": record.name,
            "request_id": request_id_ctx.get(),
            "correlation_id": correlation_id_ctx.get(),
            "message": redact_sensitive(record.getMessage()),
        }
        for attr in ("operation", "duration_ms", "error_code", "tx_ref", "user_id", "status_code"):
            val = getattr(record, attr, None)
            if val is not None:
                payload[attr] = redact_sensitive(val)
        if record.exc_info and settings.APP_DEBUG:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


class CompactFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        duration = getattr(record, "duration_ms", None)
        suffix = f" ({duration}ms)" if duration is not None else ""
        return f"[{record.levelname}] {redact_sensitive(record.getMessage())}{suffix}"


def configure_logging(service_name: str = "piggyvault-api") -> logging.Logger:
    root = logging.getLogger()
    root.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
    root.handlers.clear()
    handler = logging.StreamHandler()
    if settings.LOG_FORMAT.lower() == "json" and settings.is_production:
        handler.setFormatter(JsonFormatter(service_name=service_name))
    else:
        handler.setFormatter(CompactFormatter())
    root.addHandler(handler)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    return logging.getLogger("piggyvault")


logger = configure_logging()
