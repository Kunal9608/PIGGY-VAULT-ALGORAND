# Session Management Report

- **Single-Device Enforcement**: Enforced both transactionally in `verify_otp_and_login` (`SELECT ... FOR UPDATE` revoking active sessions and emitting `session.terminated` SSE) and structurally in PostgreSQL via partial unique index `uq_auth_sessions_one_active_per_user` (`WHERE revoked_at IS NULL`).
- **Token Security**: >=256-bit `secrets.token_urlsafe(32)` stored only as HMAC-SHA256 digests (`compute_session_digest`), issued in `HttpOnly`, `SameSite=Lax`, `Secure` (production) cookies paired with HMAC CSRF tokens.
- **5-Day Rolling Idle Timeout**: `SESSION_IDLE_TIMEOUT_SECONDS = 432000`; passive SSE/sync endpoints use `get_current_auth_passive` (`is_meaningful_activity=False`) so background polling never extends idle sessions.
- **30-Day Absolute Lifetime**: Enforced on every request in `validate_active_session`.
