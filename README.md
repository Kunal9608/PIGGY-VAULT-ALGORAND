# PIGGY VAULT V2.0 — Enterprise Non-Custodial Algorand Savings Platform

**Release:** `2.0.0` | **Architecture:** FastAPI + PostgreSQL + Redis + Native ES Modules + PyTeal V2

PIGGY VAULT is a non-custodial blockchain savings SaaS platform where user funds are enforced by an immutable Algorand smart contract (Box Storage) and unlocked strictly when the on-chain ALGO target or deadline timestamp is reached.

---

## Core Architecture

- **Frontend (`frontend/`)**: Native HTML5, CSS3 design tokens (Light / Dark / System themes), Vanilla JS ES Modules, History API SPA router, Server-Sent Events (SSE), locally hosted browser bundles (`frontend/vendor/`). **Zero Vite, zero Node.js runtime, zero frontend build step.**
- **Backend (`backend/`)**: Python 3.11 + FastAPI + Uvicorn + Async SQLAlchemy 2.x + Pydantic Settings + Structured JSON Logging. Serves both `/api/v1/*` and the frontend under a single origin.
- **Database (`backend/alembic/`)**: PostgreSQL 16/18 with 29 normalized tables, exact integer `microALGO` accounting (`1 ALGO = 1,000,000 microALGO`), balanced double-entry ledger, and Alembic migrations.
- **Blockchain (`blockchain/`)**: Hardened TEAL v8 smart contract (`piggy_vault_v2.py`), ARC-60/SIWA wallet ownership verification, independent transaction confirmation, and reconciliation engine. Legacy App ID `757858796` is preserved read-only.
- **Messaging & Workers (`backend/app/workers/`)**: Redis caching/rate-limiting + Brevo Transactional Email API priority queue (`P0`–`P3`) + background reconciliation and maintenance workers.

---

## Quick Start (Local Development)

1. **Install Python dependencies:**
   ```powershell
   pip install -r backend/requirements.txt
   ```

2. **Configure root `.env`:**
   ```powershell
   copy .env.example .env
   python scripts/generate_secrets.py --write-env
   ```
   Update `DATABASE_URL`, `REDIS_URL` (optional in dev), and `BREVO_API_KEY` in the single root `.env` file.

3. **Run PostgreSQL migrations:**
   ```powershell
   cd backend
   alembic upgrade head
   cd ..
   ```

4. **Bootstrap an initial Admin user (optional):**
   ```powershell
   python scripts/bootstrap_admin.py --email admin@example.com --username platform_admin
   ```

5. **Run Application & Workers:**
   ```powershell
   uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
   python backend/app/workers/runner.py --mode all
   ```
   Open `http://localhost:8000` in your browser.

---

## Docker Compose Deployment

```bash
cp .env.example .env
python scripts/generate_secrets.py --write-env
docker compose up --build
```

---

## Testing & Preflight

```powershell
ruff check backend blockchain scripts tests
pytest -v
python scripts/production_preflight.py
```

See `docs/reports/` for complete audit, security, smart contract, migration, and verification reports.
