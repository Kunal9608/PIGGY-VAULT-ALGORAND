# Security Policy — PIGGY VAULT V2.0

## Non-Custodial Guarantee

PIGGY VAULT never generates, stores, transmits, or has access to user wallet private keys or recovery phrases. All funds locked in savings vaults reside in Algorand smart contract escrow and can only be released when the on-chain target amount or unlock deadline invariant is met. Administrators cannot withdraw, freeze, or alter on-chain user funds.

## Cryptographic Controls

- **Data at Rest**: Sensitive PII (`email`, `full_name`) is encrypted with **AES-256-GCM** using versioned keys (`DATA_ENCRYPTION_KEY`) and unique 96-bit nonces, with key rotation support (`scripts/rotate_encryption_keys.py`).
- **Searchable Blind Indexes**: HMAC-SHA256 keyed with `BLIND_INDEX_KEY`.
- **OTP Verification**: 8-character uppercase alphanumeric codes (`ABCDEFGHJKLMNPQRSTUVWXYZ23456789`) generated via `secrets`, stored strictly as challenge-bound HMAC-SHA256 digests (`OTP_HMAC_KEY`), 5-minute TTL, 5 max attempts, 60s resend cooldown.
- **Sessions**: >=256-bit opaque tokens stored as HMAC-SHA256 digests in `auth_sessions`, transmitted via `HttpOnly`, `SameSite=Lax`, `Secure` (in production) cookies, paired with CSRF token binding, 1 active device per user (`uq_auth_sessions_one_active_per_user`), 5-day rolling idle expiration, and 30-day absolute lifetime.
- **Smart Contract V2**: Immutable TEAL v8 contract (`UpdateApplication` and `DeleteApplication` rejected), `RekeyTo` / `CloseRemainderTo` zero-address checks, overflow guards, fixed-length 48-byte box isolation, caller-funded inner transaction fee pooling, and explicit 35,000 microALGO refundable MBR reserve.

## Reporting a Vulnerability

Report security findings privately to the repository maintainers. Do not open public issues with exploit details or secret material.
