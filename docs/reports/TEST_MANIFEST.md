# Test Manifest

1. `tests/unit/test_config_and_crypto.py` — Config, strict secrets, AES-256-GCM, blind index, 8-char OTP, outbox encryption, log redaction (6 tests).
2. `tests/security/test_auth_sessions_and_security.py` — Registration, OTP replay, single-device session revocation, 5-day idle expiry, passive sync, anti-enumeration, CSRF, RBAC, static isolation (2 tests).
3. `tests/financial/test_ledger_and_reconciliation.py` — Legacy SQLite mapping, Algorand ed25519 signature verification, idempotent settlement, double-entry ledger, reconciliation (3 tests).
4. `tests/blockchain/test_smart_contract_v2.py` — V2 PyTeal security invariants and artifact parity (2 tests).
5. `tests/browser/test_ui_e2e.py` — Playwright Chromium E2E passwordless registration, 8-cell OTP, theme toggle, SPA navigation, 375px mobile, zero console/page errors (1 test).
6. `tests/performance/test_latency_benchmark.py` — 100-request latency benchmark (1 test).
