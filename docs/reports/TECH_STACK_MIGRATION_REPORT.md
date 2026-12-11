# Tech Stack Migration Report (V1 -> V2.0.0)

| Layer | Legacy V1 | Enterprise V2 | Status |
|---|---|---|---|
| Frontend Build | Vite 5 + npm | Zero build (Native ES Modules + locally packaged `frontend/vendor/`) | Migrated |
| Backend Runtime | Node.js + Express 4 | Python 3.11 + FastAPI + Uvicorn | Migrated |
| Database | SQLite (`server/piggybank.db`) | PostgreSQL + Async SQLAlchemy 2.x + Alembic | Migrated |
| Email | None | Brevo Transactional API + Priority Outbox | Added |
| Smart Contract | PyTeal V1 (`757858796`) | Hardened Immutable PyTeal V2 (`piggy_vault_v2.py`) | Compiled & Verified |
