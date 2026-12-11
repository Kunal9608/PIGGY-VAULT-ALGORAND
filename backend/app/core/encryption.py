"""Defense-in-depth cryptography: AES-256-GCM field encryption, key rotation, blind indexes, HMAC OTP & session digests."""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
from typing import Dict, Optional

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from backend.app.core.config import settings


def _derive_ephemeral_dev_key(purpose: str) -> bytes:
    """Deterministic process-local fallback ONLY for non-strict development/test when .env is empty."""
    if settings.is_strict_env:
        raise RuntimeError(f"Missing mandatory production key for {purpose}.")
    seed = f"{settings.APP_SECRET_KEY or 'piggyvault-local-dev-seed'}:{purpose}".encode("utf-8")
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=b"piggyvault-v2-dev-hkdf-salt",
        info=f"piggyvault:{purpose}:v2".encode("utf-8"),
    ).derive(seed)


def _decode_aes_key(raw_b64: str, purpose: str) -> bytes:
    cleaned = (raw_b64 or "").strip()
    if not cleaned:
        return _derive_ephemeral_dev_key(purpose)
    try:
        decoded = base64.urlsafe_b64decode(cleaned.encode("utf-8"))
        if len(decoded) == 32:
            return decoded
    except Exception:
        pass
    if settings.is_strict_env:
        raise RuntimeError(f"Invalid 32-byte base64 key for {purpose}.")
    return hashlib.sha256(cleaned.encode("utf-8")).digest()


def _get_hmac_key(raw_key: str, purpose: str) -> bytes:
    cleaned = (raw_key or "").strip()
    if not cleaned:
        return _derive_ephemeral_dev_key(purpose)
    return cleaned.encode("utf-8")


def _get_key_ring() -> tuple[int, Dict[int, bytes]]:
    current_ver = settings.ENCRYPTION_KEY_VERSION
    ring: Dict[int, bytes] = {
        current_ver: _decode_aes_key(settings.DATA_ENCRYPTION_KEY, "DATA_ENCRYPTION_KEY")
    }
    for ver, key_bytes in settings.parse_previous_encryption_keys().items():
        if ver not in ring:
            ring[ver] = key_bytes
    return current_ver, ring


def encrypt_field(plaintext: Optional[str], aad: Optional[str] = None) -> Optional[str]:
    """Encrypt sensitive field using AES-256-GCM with unique 96-bit nonce and key version envelope."""
    if plaintext is None:
        return None
    val = str(plaintext)
    if val == "":
        return ""
    ver, ring = _get_key_ring()
    key = ring[ver]
    nonce = os.urandom(12)
    aes = AESGCM(key)
    aad_bytes = aad.encode("utf-8") if aad else None
    ct = aes.encrypt(nonce, val.encode("utf-8"), aad_bytes)
    nonce_b64 = base64.urlsafe_b64encode(nonce).decode("ascii")
    ct_b64 = base64.urlsafe_b64encode(ct).decode("ascii")
    return f"v{ver}:{nonce_b64}:{ct_b64}"


def decrypt_field(ciphertext: Optional[str], aad: Optional[str] = None) -> Optional[str]:
    """Decrypt AES-256-GCM versioned envelope; supports rotated previous key versions."""
    if ciphertext is None:
        return None
    val = str(ciphertext).strip()
    if val == "":
        return ""
    parts = val.split(":", 2)
    if len(parts) != 3 or not parts[0].startswith("v"):
        raise ValueError("Invalid encrypted field envelope format.")
    ver = int(parts[0][1:])
    _, ring = _get_key_ring()
    key = ring.get(ver)
    if key is None:
        raise ValueError(f"Encryption key version v{ver} is not available.")
    nonce = base64.urlsafe_b64decode(parts[1].encode("ascii"))
    ct = base64.urlsafe_b64decode(parts[2].encode("ascii"))
    aad_bytes = aad.encode("utf-8") if aad else None
    pt = AESGCM(key).decrypt(nonce, ct, aad_bytes)
    return pt.decode("utf-8")


def needs_key_rotation(ciphertext: Optional[str]) -> bool:
    if not ciphertext or ":" not in ciphertext:
        return False
    ver = int(ciphertext.split(":", 1)[0][1:])
    return ver != settings.ENCRYPTION_KEY_VERSION


def compute_blind_index(value: str, namespace: str = "default") -> str:
    """Keyed HMAC-SHA256 blind index for exact-match lookups on encrypted columns."""
    normalized = value.strip().lower()
    key = _get_hmac_key(settings.BLIND_INDEX_KEY, "BLIND_INDEX_KEY")
    msg = f"{namespace}:{normalized}".encode("utf-8")
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def compute_otp_digest(challenge_id: str, otp_code: str, purpose: str) -> str:
    """Challenge-bound HMAC-SHA256 digest for OTP verification (never stores plaintext OTP)."""
    normalized = otp_code.strip().upper()
    key = _get_hmac_key(settings.OTP_HMAC_KEY, "OTP_HMAC_KEY")
    msg = f"otp:{purpose}:{challenge_id}:{normalized}".encode("utf-8")
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def verify_otp_digest(challenge_id: str, otp_code: str, purpose: str, expected_digest: str) -> bool:
    candidate = compute_otp_digest(challenge_id, otp_code, purpose)
    return hmac.compare_digest(candidate, expected_digest)


def encrypt_otp_outbox_payload(otp_code: str, outbox_id: str) -> str:
    """Encrypt transient OTP payload for outbox queue delivery using dedicated HKDF subkey."""
    base_key = _decode_aes_key(settings.DATA_ENCRYPTION_KEY, "DATA_ENCRYPTION_KEY")
    otp_hmac = _get_hmac_key(settings.OTP_HMAC_KEY, "OTP_HMAC_KEY")
    subkey = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=otp_hmac[:32].ljust(32, b"\x00"),
        info=b"piggyvault:otp-outbox:v2",
    ).derive(base_key)
    nonce = os.urandom(12)
    ct = AESGCM(subkey).encrypt(nonce, otp_code.encode("utf-8"), outbox_id.encode("utf-8"))
    return f"otp1:{base64.urlsafe_b64encode(nonce).decode('ascii')}:{base64.urlsafe_b64encode(ct).decode('ascii')}"


def decrypt_otp_outbox_payload(envelope: str, outbox_id: str) -> str:
    parts = envelope.split(":", 2)
    if len(parts) != 3 or parts[0] != "otp1":
        raise ValueError("Invalid OTP outbox envelope.")
    base_key = _decode_aes_key(settings.DATA_ENCRYPTION_KEY, "DATA_ENCRYPTION_KEY")
    otp_hmac = _get_hmac_key(settings.OTP_HMAC_KEY, "OTP_HMAC_KEY")
    subkey = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=otp_hmac[:32].ljust(32, b"\x00"),
        info=b"piggyvault:otp-outbox:v2",
    ).derive(base_key)
    nonce = base64.urlsafe_b64decode(parts[1].encode("ascii"))
    ct = base64.urlsafe_b64decode(parts[2].encode("ascii"))
    return AESGCM(subkey).decrypt(nonce, ct, outbox_id.encode("utf-8")).decode("utf-8")


def generate_session_token() -> str:
    """Generate >= 256-bit cryptographically random opaque session token."""
    return secrets.token_urlsafe(32)


def compute_session_digest(raw_token: str) -> str:
    key = _get_hmac_key(settings.SESSION_HMAC_KEY, "SESSION_HMAC_KEY")
    return hmac.new(key, raw_token.encode("utf-8"), hashlib.sha256).hexdigest()


def generate_csrf_token(session_id: str) -> str:
    nonce = secrets.token_urlsafe(16)
    key = _get_hmac_key(settings.CSRF_SECRET_KEY, "CSRF_SECRET_KEY")
    sig = hmac.new(key, f"{session_id}:{nonce}".encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{nonce}.{sig}"


def verify_csrf_token(token: str, session_id: str) -> bool:
    if not token or "." not in token:
        return False
    nonce, sig = token.split(".", 1)
    key = _get_hmac_key(settings.CSRF_SECRET_KEY, "CSRF_SECRET_KEY")
    expected = hmac.new(key, f"{session_id}:{nonce}".encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig, expected)


def compute_audit_hmac(payload_str: str) -> str:
    key = _get_hmac_key(settings.AUDIT_INTEGRITY_KEY, "AUDIT_INTEGRITY_KEY")
    return hmac.new(key, payload_str.encode("utf-8"), hashlib.sha256).hexdigest()
