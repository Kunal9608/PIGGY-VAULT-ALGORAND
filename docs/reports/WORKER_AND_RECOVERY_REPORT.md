# Worker & Crash Recovery Report

- **Modes (`backend/app/workers/runner.py`)**: `email`, `reconciliation`, `maintenance`, `all`.
- **Lease & Crash Recovery**: Maintenance loop reclaims expired `BackgroundJob` leases (`lease_expires_at < now`), revokes expired idle/absolute sessions, purges stale `auth_challenges`, `event_outbox`, and `idempotency_keys`, and handles `SIGINT`/`SIGTERM` gracefully.
- **Email Recovery**: Uses `SELECT ... FOR UPDATE SKIP LOCKED` on `email_outbox` with exponential backoff and dead-letter state.
