# Master Findings Register

| ID | Category | Finding | Resolution | Status |
|---|---|---|---|---|
| F-01 | Legacy Stack | Node/Express + Vite + SQLite with `node_modules` in Git | Replaced with FastAPI + PostgreSQL + Native ES Modules | Resolved |
| F-02 | Smart Contract | V1 allowed unrestricted creator update/delete & lacked RekeyTo/CloseRemainderTo guards | Hardened immutable V2 contract (`piggy_vault_v2.py`) compiled & verified | Resolved |
| F-03 | Legacy Data | SQLite showed 2.0 ALGO while Testnet App 757858796 had 0 boxes | Marked `legacy_unverified=True` in migration & reconciliation | Resolved |
| F-04 | Performance | Redis connection refusal caused ~4s request latency | Added 30s reconnect backoff in `RedisManager` (`p95=1.60ms`) | Resolved |
| F-05 | Browser CSP | Pera Wallet config/fonts triggered CSP violations in Playwright | Allowlisted `*.perawallet.app` & Google Fonts styles used by Pera modal | Resolved |
| F-06 | External Infra | Live PostgreSQL password, Redis, Brevo key, and V2 App deployment pending runtime secrets | Documented in preflight & release gate | Open (Env) |
