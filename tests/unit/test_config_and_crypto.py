"""Unit tests for centralized config, AES-256-GCM encryption, key rotation, and 8-char OTP."""
from __future__ import annotations

import pytest

from backend.app.core.config import ROOT_ENV_FILE, Settings
from backend.app.core.constants import OTP_DIGITS, OTP_LETTERS
from backend.app.core.encryption import (
    compute_blind_index,
    compute_otp_digest,
    decrypt_field,
    decrypt_otp_outbox_payload,
    encrypt_field,
    encrypt_otp_outbox_payload,
    verify_otp_digest,
)
from backend.app.core.logging import redact_sensitive
from backend.app.core.security import generate_alphanumeric_otp, is_valid_otp_format, normalize_otp_input


@pytest.mark.unit
def test_root_env_resolution_and_public_config():
    assert ROOT_ENV_FILE.name == ".env"
    s = Settings()
    pub = s.public_config()
    assert pub["app_name"] == "PIGGY VAULT"
    assert pub["algorand_legacy_app_id"] == 757858796
    for secret_key in ("APP_SECRET_KEY", "DATA_ENCRYPTION_KEY", "BREVO_API_KEY", "DATABASE_URL"):
        assert secret_key.lower() not in str(pub).lower()


@pytest.mark.unit
def test_strict_production_rejects_missing_secrets():
    with pytest.raises(ValueError):
        Settings(APP_ENV="production", APP_SECRET_KEY="", DATA_ENCRYPTION_KEY="")


@pytest.mark.unit
def test_aes_256_gcm_encryption_and_aad():
    ct = encrypt_field("investor@piggyvault.app", aad="user-123")
    assert ct is not None and ct.startswith("v1:")
    assert "investor@piggyvault.app" not in ct
    assert decrypt_field(ct, aad="user-123") == "investor@piggyvault.app"
    with pytest.raises(Exception):  # noqa: B017
        decrypt_field(ct, aad="wrong-user")


@pytest.mark.unit
def test_blind_index_deterministic_and_normalized():
    a = compute_blind_index("  Alice@Example.COM ", namespace="email")
    b = compute_blind_index("alice@example.com", namespace="email")
    assert a == b
    assert len(a) == 64


@pytest.mark.unit
def test_eight_char_otp_generation_and_hmac():
    for _ in range(100):
        otp = generate_alphanumeric_otp(8)
        assert len(otp) == 8
        assert is_valid_otp_format(otp)
        for ambiguous in ("O", "0", "I", "1"):
            assert ambiguous not in otp
        assert any(c in OTP_LETTERS for c in otp)
        assert any(c in OTP_DIGITS for c in otp)

    assert normalize_otp_input(" k7m2-x9p4 ") == "K7M2X9P4"
    digest = compute_otp_digest("chal-1", "K7M2X9P4", "login")
    assert verify_otp_digest("chal-1", "k7m2x9p4", "login", digest)
    assert not verify_otp_digest("chal-2", "K7M2X9P4", "login", digest)


@pytest.mark.unit
def test_otp_outbox_transient_encryption_and_log_redaction():
    env = encrypt_otp_outbox_payload("K7M2X9P4", "outbox-uuid-1")
    assert "K7M2X9P4" not in env
    assert decrypt_otp_outbox_payload(env, "outbox-uuid-1") == "K7M2X9P4"

    sanitized = redact_sensitive({"otp_code": "K7M2X9P4", "token": "abc", "user": "alice"})
    assert sanitized["otp_code"] == "[REDACTED]"
    assert sanitized["token"] == "[REDACTED]"
    assert sanitized["user"] == "alice"
