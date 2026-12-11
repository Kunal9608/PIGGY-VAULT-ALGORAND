"""Centralized Pydantic Settings resolved from the single root .env file."""
from __future__ import annotations

import base64
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]
ROOT_ENV_FILE = ROOT_DIR / ".env"

_PLACEHOLDER_MARKERS = {
    "",
    "change_me",
    "changeme",
    "replace_me",
    "secret",
    "dev-secret",
    "your-secret-here",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    # APPLICATION
    APP_NAME: str = "PIGGY VAULT"
    APP_VERSION: str = "2.0.0"
    APP_ENV: str = "development"
    APP_DEBUG: bool = False
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000
    APP_BASE_URL: str = "http://localhost:8000"
    API_PREFIX: str = "/api/v1"

    # DATABASE
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/piggyvault_v2"
    DATABASE_POOL_SIZE: int = 3
    DATABASE_MAX_OVERFLOW: int = 1
    DATABASE_POOL_TIMEOUT: int = 5
    DATABASE_POOL_RECYCLE: int = 300
    DATABASE_SSL_MODE: str = "prefer"
    DATABASE_CONNECT_TIMEOUT: int = 15
    DATABASE_COMMAND_TIMEOUT: int = 10
    DATABASE_POOL_PRE_PING: bool = True
    REDIS_SOCKET_TIMEOUT: float = 1.0
    REDIS_MAX_CONNECTIONS: int = 32

    # REDIS
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_KEY_PREFIX: str = "piggyvault"
    REDIS_CONNECT_TIMEOUT: int = 5

    # SECURITY
    APP_SECRET_KEY: str = ""
    DATA_ENCRYPTION_KEY: str = ""
    ENCRYPTION_KEY_VERSION: int = 1
    DATA_ENCRYPTION_KEYS_PREVIOUS: str = ""
    BLIND_INDEX_KEY: str = ""
    OTP_HMAC_KEY: str = ""
    SESSION_HMAC_KEY: str = ""
    CSRF_SECRET_KEY: str = ""
    AUDIT_INTEGRITY_KEY: str = ""

    # AUTHENTICATION
    OTP_LENGTH: int = 8
    OTP_EXPIRY_SECONDS: int = 300
    OTP_MAX_ATTEMPTS: int = 5
    OTP_RESEND_COOLDOWN_SECONDS: int = 60
    OTP_REQUEST_LIMIT_PER_HOUR: int = 5
    OTP_IP_LIMIT_PER_HOUR: int = 20

    # SESSION
    MAX_ACTIVE_SESSIONS: int = 1
    SESSION_IDLE_TIMEOUT_SECONDS: int = 432000  # 5 days
    SESSION_ABSOLUTE_TIMEOUT_DAYS: int = 30
    SESSION_ACTIVITY_WRITE_INTERVAL_SECONDS: int = 60
    SESSION_COOKIE_NAME: str = "piggy_session"
    SESSION_COOKIE_SECURE: bool = True
    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = "lax"
    STEP_UP_AUTH_VALIDITY_SECONDS: int = 300

    # BREVO EMAIL
    BREVO_API_KEY: str = ""
    BREVO_SENDER_EMAIL: str = "noreply@piggyvault.app"
    BREVO_SENDER_NAME: str = "PIGGY VAULT"
    BREVO_WEBHOOK_SECRET: str = ""
    EMAIL_ENABLED: bool = True
    EMAIL_MAX_RETRIES: int = 5
    EMAIL_REQUEST_TIMEOUT_SECONDS: int = 15
    EMAIL_WORKER_CONCURRENCY: int = 5

    # ALGORAND
    ALGORAND_NETWORK: str = "testnet"
    ALGORAND_ALGOD_URL: str = "https://testnet-api.algonode.cloud"
    ALGORAND_ALGOD_TOKEN: str = ""
    ALGORAND_INDEXER_URL: str = "https://testnet-idx.algonode.cloud"
    ALGORAND_INDEXER_TOKEN: str = ""
    ALGORAND_LEGACY_APP_ID: int = 757858796
    ALGORAND_V2_APP_ID: Optional[int] = None
    ALGORAND_CONFIRMATION_ROUNDS: int = 10
    ALGORAND_RECONCILIATION_INTERVAL_SECONDS: int = 60

    # PRICE PROVIDER
    COINGECKO_API_KEY: str = ""
    PRICE_CACHE_TTL_SECONDS: int = 60
    PRICE_MAX_STALE_SECONDS: int = 300
    PRICE_REQUEST_TIMEOUT_SECONDS: int = 10

    # REALTIME
    SSE_HEARTBEAT_INTERVAL_SECONDS: int = 15
    SSE_RECONNECT_MAX_SECONDS: int = 30
    EVENT_RETENTION_DAYS: int = 7

    # BACKGROUND WORKERS
    WORKER_CONCURRENCY: int = 4
    WORKER_POLL_INTERVAL_SECONDS: int = 5
    JOB_MAX_RETRIES: int = 5
    JOB_LEASE_TIMEOUT_SECONDS: int = 120
    JOB_RETRY_BASE_SECONDS: int = 10

    # API
    GLOBAL_RATE_LIMIT_PER_MINUTE: int = 300
    AUTHENTICATED_RATE_LIMIT_PER_MINUTE: int = 120
    PUBLIC_RATE_LIMIT_PER_MINUTE: int = 60
    FINANCIAL_RATE_LIMIT_PER_MINUTE: int = 10
    MAX_REQUEST_SIZE_BYTES: int = 1048576
    ALLOWED_ORIGINS: str = "http://localhost:8000"

    # LOGGING
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"
    LOG_SENSITIVE_DATA: bool = False

    # ADMIN BOOTSTRAP
    BOOTSTRAP_ADMIN_EMAIL: str = ""
    BOOTSTRAP_ADMIN_USERNAME: str = ""

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.strip().lower() in {"production", "prod"}

    @property
    def is_strict_env(self) -> bool:
        return self.APP_ENV.strip().lower() in {"production", "prod", "staging"}

    @property
    def allowed_origins_list(self) -> List[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def sync_database_url(self) -> str:
        url = self.DATABASE_URL
        if url.startswith("postgresql+asyncpg://"):
            return url.replace("postgresql+asyncpg://", "postgresql+psycopg2://", 1)
        return url

    @field_validator("ALGORAND_V2_APP_ID", mode="before")
    @classmethod
    def empty_app_id_to_none(cls, v):
        if v == "" or v is None:
            return None
        return int(v)

    @field_validator("DATABASE_URL", mode="after")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        val = (v or "").strip()
        if val.startswith("postgres://"):
            val = val.replace("postgres://", "postgresql+asyncpg://", 1)
        elif val.startswith("postgresql://") and not val.startswith("postgresql+"):
            val = val.replace("postgresql://", "postgresql+asyncpg://", 1)
        elif val.startswith("postgresql+psycopg2://"):
            val = val.replace("postgresql+psycopg2://", "postgresql+asyncpg://", 1)
        return val

    @model_validator(mode="after")
    def validate_security_and_db(self) -> "Settings":
        if self.OTP_LENGTH != 8:
            raise ValueError("OTP_LENGTH must be exactly 8 per V2 security policy.")
        if self.MAX_ACTIVE_SESSIONS != 1:
            raise ValueError("MAX_ACTIVE_SESSIONS must be 1 for single-device enforcement.")
        if self.SESSION_IDLE_TIMEOUT_SECONDS != 432000:
            raise ValueError("SESSION_IDLE_TIMEOUT_SECONDS must be 432000 (5 days).")

        required_secrets = {
            "APP_SECRET_KEY": self.APP_SECRET_KEY,
            "DATA_ENCRYPTION_KEY": self.DATA_ENCRYPTION_KEY,
            "BLIND_INDEX_KEY": self.BLIND_INDEX_KEY,
            "OTP_HMAC_KEY": self.OTP_HMAC_KEY,
            "SESSION_HMAC_KEY": self.SESSION_HMAC_KEY,
            "CSRF_SECRET_KEY": self.CSRF_SECRET_KEY,
            "AUDIT_INTEGRITY_KEY": self.AUDIT_INTEGRITY_KEY,
        }

        if self.is_strict_env:
            for name, value in required_secrets.items():
                cleaned = (value or "").strip()
                if not cleaned or cleaned.lower() in _PLACEHOLDER_MARKERS or len(cleaned) < 32:
                    raise ValueError(
                        f"{name} must be configured with >= 32 characters in {self.APP_ENV} environment."
                    )
            try:
                raw_key = base64.urlsafe_b64decode(self.DATA_ENCRYPTION_KEY.encode("utf-8"))
                if len(raw_key) != 32:
                    raise ValueError("DATA_ENCRYPTION_KEY must decode to exactly 32 bytes (AES-256).")
            except Exception as exc:
                raise ValueError("DATA_ENCRYPTION_KEY must be valid urlsafe base64 32-byte key.") from exc

            if self.ALGORAND_NETWORK.lower() == "mainnet" and not self.ALGORAND_V2_APP_ID:
                raise ValueError("Mainnet requires an explicitly deployed ALGORAND_V2_APP_ID.")

        # Ensure PostgreSQL URL has valid sslmode in strict mode
        if self.DATABASE_URL.startswith("postgresql") and self.is_strict_env:
            parsed = urlsplit(self.DATABASE_URL)
            query = dict(parse_qsl(parsed.query, keep_blank_values=True))
            if "ssl" not in query and "sslmode" not in query and self.DATABASE_SSL_MODE:
                query["sslmode"] = self.DATABASE_SSL_MODE
                self.DATABASE_URL = urlunsplit(
                    (parsed.scheme, parsed.netloc, parsed.path, urlencode(query), parsed.fragment)
                )
        return self

    def parse_previous_encryption_keys(self) -> Dict[int, bytes]:
        keys: Dict[int, bytes] = {}
        raw = (self.DATA_ENCRYPTION_KEYS_PREVIOUS or "").strip()
        if not raw:
            return keys
        for item in raw.split(","):
            item = item.strip()
            if not item or ":" not in item:
                continue
            ver_str, b64_key = item.split(":", 1)
            ver = int(ver_str.lstrip("vV"))
            decoded = base64.urlsafe_b64decode(b64_key.encode("utf-8"))
            if len(decoded) == 32:
                keys[ver] = decoded
        return keys

    def public_config(self) -> dict:
        """Explicitly allowlisted public configuration (zero secrets)."""
        return {
            "app_name": self.APP_NAME,
            "app_version": self.APP_VERSION,
            "environment": self.APP_ENV,
            "algorand_network": self.ALGORAND_NETWORK,
            "algorand_algod_url": self.ALGORAND_ALGOD_URL,
            "algorand_indexer_url": self.ALGORAND_INDEXER_URL,
            "algorand_v2_app_id": self.ALGORAND_V2_APP_ID,
            "algorand_legacy_app_id": self.ALGORAND_LEGACY_APP_ID,
            "otp_length": self.OTP_LENGTH,
            "otp_expiry_seconds": self.OTP_EXPIRY_SECONDS,
            "otp_resend_cooldown_seconds": self.OTP_RESEND_COOLDOWN_SECONDS,
            "session_idle_timeout_seconds": self.SESSION_IDLE_TIMEOUT_SECONDS,
            "features": {
                "passwordless_only": True,
                "single_device_session": True,
                "sse_realtime": True,
                "legacy_vault_readonly_claim": True,
            },
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
