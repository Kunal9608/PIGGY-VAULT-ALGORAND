"""Authentication security helpers: 8-char alphanumeric OTP, input normalization, and step-up checks."""
from __future__ import annotations

import re
import secrets
from datetime import datetime, timezone

from backend.app.core.constants import OTP_ALPHABET, OTP_DIGITS, OTP_LETTERS

_USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,32}$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def generate_alphanumeric_otp(length: int = 8) -> str:
    """Generate a cryptographically secure 8-character uppercase OTP excluding O, 0, I, 1."""
    if length != 8:
        raise ValueError("OTP length must be 8.")
    chars = [
        secrets.choice(OTP_LETTERS),
        secrets.choice(OTP_DIGITS),
    ]
    chars.extend(secrets.choice(OTP_ALPHABET) for _ in range(length - 2))
    # Fisher-Yates shuffle via secrets.randbelow
    for i in range(len(chars) - 1, 0, -1):
        j = secrets.randbelow(i + 1)
        chars[i], chars[j] = chars[j], chars[i]
    return "".join(chars)


def normalize_otp_input(raw: str) -> str:
    """Safely normalize user-submitted OTP (strip whitespace/dashes, uppercase)."""
    cleaned = re.sub(r"[\s\-]+", "", str(raw or "")).upper()
    return cleaned


def is_valid_otp_format(otp: str) -> bool:
    if len(otp) != 8:
        return False
    if any(c not in OTP_ALPHABET for c in otp):
        return False
    has_letter = any(c in OTP_LETTERS for c in otp)
    has_digit = any(c in OTP_DIGITS for c in otp)
    return has_letter and has_digit


def normalize_identifier(identifier: str) -> tuple[str, str]:
    """Return (kind, normalized_value) where kind is 'email' or 'username'."""
    val = (identifier or "").strip().lower()
    if "@" in val:
        if not _EMAIL_RE.match(val):
            raise ValueError("Invalid email format.")
        return "email", val
    if not _USERNAME_RE.match(val):
        raise ValueError("Invalid username format.")
    return "username", val


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
