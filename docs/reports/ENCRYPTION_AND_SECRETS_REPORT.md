# Encryption & Secrets Report

- **Single Root `.env`**: Resolved via `ROOT_DIR / ".env"` in `backend/app/core/config.py`; excluded from Git (`.gitignore`) and Docker (`.dockerignore`).
- **AES-256-GCM Field Encryption**: Versioned envelopes `v{ver}:{nonce_b64}:{ct_b64}` with 96-bit random nonces and AAD binding (`encrypt_field` / `decrypt_field`).
- **Key Rotation**: Multi-version key ring via `DATA_ENCRYPTION_KEYS_PREVIOUS` and `scripts/rotate_encryption_keys.py`.
- **Blind Indexes**: Keyed HMAC-SHA256 (`compute_blind_index`) for encrypted email lookups.
- **Log Redaction**: `JsonFormatter` + `redact_sensitive` automatically masks OTPs, tokens, cookies, and API keys.
