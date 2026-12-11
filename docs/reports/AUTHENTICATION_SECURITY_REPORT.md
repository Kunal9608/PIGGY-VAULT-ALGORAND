# Authentication Security Report

- **Passwordless Only**: No password fields, creation, or reset endpoints exist (`frontend/js/auth/login.js`, `backend/app/api/v1/auth.py`).
- **Unified Login**: Administrators and investors share `/login`; roles resolve strictly from `user_roles` in PostgreSQL.
- **8-Character OTP**: Generated via `secrets` from `ABCDEFGHJKLMNPQRSTUVWXYZ23456789` (excluding `O`, `0`, `I`, `1`), requiring >=1 letter and >=1 digit.
- **Challenge Protection**: Stored as challenge-bound HMAC-SHA256 digests (`compute_otp_digest`), 300s expiry, 5 max attempts, 60s resend cooldown, replay-proof atomic consumption (`consumed_at`), and uniform 202 anti-enumeration responses.
- **Verification**: Covered by `tests/unit/test_config_and_crypto.py` and `tests/security/test_auth_sessions_and_security.py`.
