# Changelog

## [2.0.0] - 2026-12-11

### Added
- Enterprise FastAPI backend (`backend/`) replacing Node.js/Express.
- 29-table normalized PostgreSQL schema with Alembic migrations (`0001_v2_initial`), exact `microALGO` integer accounting, `Numeric(18,6)` INR quotes, double-entry operational ledger, and idempotency keys.
- Passwordless 8-character alphanumeric OTP authentication + single-device session enforcement + 5-day idle / 30-day absolute expiry + step-up OTP.
- Brevo Transactional Email API integration with 16 Jinja2 HTML templates, priority queue (`P0`–`P3`), transient OTP encryption, and webhook verification.
- Hardened immutable PyTeal V2 smart contract (`blockchain/contracts/piggy_vault_v2.py`) compiled to TEAL v8.
- Zero-Vite native HTML5/CSS3/ES-module frontend (`frontend/`) with Light/Dark/System themes, Pera Wallet ownership verification, History API SPA routing, SSE real-time updates, Investor Dashboard, and Admin Console.
- Background workers (`backend/app/workers/runner.py`), SQLite-to-PostgreSQL migration tool (`scripts/migrate_legacy_data.py`), Docker, Docker Compose, Render blueprint, and GitHub Actions CI.

### Removed
- Vite build toolchain, React/node_modules runtime requirements, Express server, and SQLite production dependency.
