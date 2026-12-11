# PIGGY VAULT V2.0 — Enterprise Non-Custodial Algorand Savings Platform

**Release:** `2.0.0` | **Architecture:** FastAPI + PostgreSQL (Neon / Supabase) + Redis + Native ES Modules + PyTeal V2

PIGGY VAULT is a non-custodial blockchain savings SaaS platform where user funds are enforced by an immutable Algorand smart contract (Box Storage) and unlocked strictly when the on-chain ALGO target or deadline timestamp is reached.

---

## Core Architecture

- **Frontend (`frontend/`)**: Native HTML5, CSS3 design tokens (Enterprise Dark UI), Vanilla JS ES Modules, History API SPA router, Server-Sent Events (SSE), and locally hosted browser bundles (`frontend/vendor/`). **Zero Vite, zero Node.js runtime, zero frontend build step.**
- **Backend (`backend/`)**: Python 3.11 + FastAPI + Uvicorn + Async SQLAlchemy 2.x (with PgBouncer transaction-pool compatibility for Supabase/Neon) + Pydantic Settings + Structured/Compact Logging. Serves both `/api/v1/*` and the frontend under a single origin.
- **Database (`backend/alembic/`)**: PostgreSQL 16/18 with 29 normalized tables, exact integer `microALGO` accounting (`1 ALGO = 1,000,000 microALGO`), balanced double-entry ledger, and Alembic migrations.
- **Blockchain (`blockchain/`)**: Hardened TEAL v8 smart contract (`piggy_vault_v2.py`), ARC-60/SIWA wallet ownership verification, independent transaction confirmation, and reconciliation engine. Legacy App ID `757858796` is preserved read-only.
- **Messaging & Workers (`backend/app/workers/`)**: Redis caching/rate-limiting (with bounded local fallback) + Brevo Transactional Email API (`P0`–`P3` priority queue with HTML + plain-text MIME) + consolidated `--mode all` background worker.

---

## Quick Start (No Docker — Single Command)

1. **Install Python dependencies:**
   ```powershell
   pip install -r backend/requirements.txt
   ```

2. **Configure root `.env`:**
   ```powershell
   copy .env.example .env
   python scripts/generate_secrets.py --write-env
   ```
   Update `DATABASE_URL` (PostgreSQL / Neon / Supabase), `REDIS_URL` (optional in dev), and `BREVO_API_KEY` / `BREVO_SENDER_EMAIL` in the root `.env` file.

3. **Run everything with one command:**
   ```powershell
   python main.py
   ```
   `main.py` verifies PostgreSQL, applies Alembic migrations, bootstraps the optional admin user, starts background workers, prints live Database/Redis/Brevo/Algorand status alerts, and prints the live URLs (`http://localhost:8000`, `/login`, `/register`, `/api/docs`).

---

## Docker Compose Deployment

Runs Redis, database migrations (`migrate`), FastAPI (`web`), and consolidated background workers (`worker --mode all`) against your external PostgreSQL (`DATABASE_URL` in `.env`):

```bash
cp .env.example .env
python scripts/generate_secrets.py --write-env
docker compose up --build --force-recreate
```

Both `web` and `worker` print real-time **Database**, **Redis**, **Brevo**, and **Algorand** connectivity status alerts on startup.

---

## Testing & Preflight

```powershell
ruff check main.py backend blockchain scripts tests
pytest tests/unit/ tests/security/ -v
python scripts/production_preflight.py
```

See `docs/reports/` for complete audit, security, smart contract, migration, and verification reports.
