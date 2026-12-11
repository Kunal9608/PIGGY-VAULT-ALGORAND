<div align="center">

# PIGGY VAULT V2.0

**Enterprise Non-Custodial Algorand Savings & Goal-Locking SaaS**

[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Algorand](https://img.shields.io/badge/Algorand-PyTeal_v8-000000?style=for-the-badge&logo=algorand&logoColor=white)](https://developer.algorand.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon_%2F_Supabase-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Redis](https://img.shields.io/badge/Redis-7_Alpine-DC382D?style=for-the-badge&logo=redis&logoColor=white)](https://redis.io/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)

[Architecture](#architecture) • [Key Features](#key-features) • [Quick Start](#quick-start-no-docker) • [Docker Deployment](#docker-compose-deployment) • [Project Structure](#project-structure) • [Testing](#testing--preflight)

</div>

---

## Overview

**PIGGY VAULT V2.0** is a non-custodial blockchain savings platform on **Algorand**. Users create goal-based savings vaults in `INR` or `ALGO`, lock funds inside an immutable **TEAL v8** smart contract (per-vault Box Storage), and unlock withdrawals strictly when the on-chain target balance or lock deadline is reached.

The platform runs under a **single origin** (`FastAPI` serving `/api/v1/*` and a zero-build native ES-module SPA) with **exact `microALGO` integer accounting** (`1 ALGO = 1,000,000 microALGO`), passwordless single-device OTP authentication, and real-time SSE updates.

---

## Key Features

| Area | Capabilities |
| :--- | :--- |
| **Non-Custodial Smart Contract** | Hardened immutable TEAL v8 contract (`blockchain/contracts/piggy_vault_v2.py`) using Algorand Box Storage; legacy App `757858796` preserved read-only. |
| **Passwordless Auth & Security** | 8-character alphanumeric OTP (`60s` resend cooldown), single active device session enforcement, AES-256-GCM field encryption, blind indexes, and CSRF protection. |
| **Enterprise Dark UI** | Zero-Vite native HTML5/CSS3/ES-module SPA (`#08090B` canvas, `#A000A8` primary magenta), layout-matched skeletons, custom modals (ToS/Privacy), and live ALGO/INR ticker. |
| **Wallet & Reconciliation** | Pera Wallet & ARC-60/SIWA signature verification (`frontend/vendor/`), independent on-chain confirmation tracking, and automated reconciliation worker. |
| **Ledger & Real-Time Events** | 29-table PostgreSQL schema, balanced double-entry ledger, idempotency keys, and live Server-Sent Events (SSE). |
| **Email & Observability** | Brevo Transactional Email API (`P0`–`P3` priority outbox with HTML + plain-text MIME), compact dev logs, and live DB/Redis/Brevo/Algorand startup alerts. |

---

## Architecture

```mermaid
flowchart LR
    User["Browser SPA<br/>(Native ESM + Pera Wallet)"] -->|HTTPS / SSE| Web["FastAPI Server<br/>(Single Origin :8000)"]
    Web -->|Async SQLAlchemy + PgBouncer Safe| DB[("PostgreSQL<br/>Neon / Supabase")]
    Web -->|Cache & Pub/Sub| Redis[("Redis 7<br/>+ Local Fallback")]
    Worker["Consolidated Worker<br/>(--mode all)"] --> DB
    Worker --> Redis
    Worker -->|P0-P3 Outbox| Brevo["Brevo Email API"]
    Worker -->|Reconcile & Confirm| Algo["Algorand Testnet / Mainnet"]
    User -->|Sign Txns| Algo
```

---

## Quick Start (No Docker)

Run the entire stack (migrations, admin bootstrap, background workers, API, and frontend) with **one command**:

### 1. Install dependencies
```powershell
pip install -r backend/requirements.txt
```

### 2. Configure environment
```powershell
copy .env.example .env
python scripts/generate_secrets.py --write-env
```
Update these keys in your root `.env`:
- `DATABASE_URL` — PostgreSQL connection string (Neon, Supabase pooler port `6543`, or local Postgres)
- `REDIS_URL` — Redis URL (optional in dev; falls back cleanly to bounded in-memory cache)
- `BREVO_API_KEY` & `BREVO_SENDER_EMAIL` — For transactional OTP and alert emails

### 3. Launch everything
```powershell
python main.py
```
`main.py` automatically verifies PostgreSQL, runs Alembic migrations, bootstraps the configured admin account, starts background workers, and prints live service alerts (`Database`, `Redis`, `Brevo`, `Algorand`) along with clickable URLs:
- **App / Frontend:** `http://localhost:8000`
- **Login / Register:** `http://localhost:8000/login` · `http://localhost:8000/register`
- **API Docs (Dev):** `http://localhost:8000/api/docs`
- **Health Checks:** `http://localhost:8000/api/v1/health/live` · `/api/v1/health/ready`

---

## Docker Compose Deployment

The Docker setup runs **Redis**, **Alembic migrations (`migrate`)**, **FastAPI (`web`)**, and **consolidated workers (`worker --mode all`)** connected to your external PostgreSQL database (`DATABASE_URL` in `.env`):

```bash
cp .env.example .env
python scripts/generate_secrets.py --write-env
docker compose up --build --force-recreate
```

Both `web` and `worker` emit real-time startup alerts confirming **Database** (`CONNECTED`/`FAILED`), **Redis** (`CONNECTED`/`FAILED`), **Brevo**, and **Algorand** status.

---

## Project Structure

```text
PIGGY-VAULT-ALGORAND/
├── main.py                     # Single-command local launcher (API + workers + migrations)
├── docker-compose.yml          # Redis + migrate + web + consolidated worker
├── Dockerfile                  # Python 3.11 slim production container
├── render.yaml                 # Render Blueprint (web, worker, Redis, Postgres)
├── backend/
│   ├── alembic/                # Database migrations (29-table V2 schema)
│   ├── app/
│   │   ├── api/v1/             # Auth, Vaults, Wallets, Transactions, Ledger, Admin, SSE
│   │   ├── core/               # Config, AES-256-GCM crypto, HMAC, logging, exceptions
│   │   ├── database/           # Async SQLAlchemy engine (PgBouncer/pooler compatible)
│   │   ├── integrations/       # Algorand, Brevo, CoinGecko, Redis clients
│   │   ├── models/             # SQLAlchemy 2.x ORM models
│   │   ├── services/           # Auth, Tx Engine, Ledger, Reconciliation, Email Outbox
│   │   ├── templates/emails/   # 16 responsive HTML email templates
│   │   └── workers/            # Consolidated email, reconciliation & maintenance runner
│   └── requirements.txt
├── frontend/
│   ├── css/                    # Enterprise dark design tokens & component styles
│   ├── js/                     # Router, store, SSE, auth, investor & admin views
│   └── vendor/                 # Locally bundled algosdk & Pera Wallet ESMs (no npm needed)
├── blockchain/
│   ├── contracts/              # TEAL v8 PyTeal contract + archived legacy contract
│   ├── artifacts/              # Compiled approval & clear TEAL programs
│   └── deployment/             # V2 deployment scripts
├── scripts/                    # Secret gen, admin bootstrap, backup/restore, preflight
├── tests/                      # Unit, security, financial, blockchain, browser & perf tests
└── docs/                       # Architecture & V2 audit/verification reports
```

---

## Testing & Preflight

```powershell
# Lint Python codebase
ruff check main.py backend blockchain scripts tests

# Run core unit & security suites
pytest tests/unit/ tests/security/ -v

# Run full test suite
pytest -v

# Run production readiness preflight
python scripts/production_preflight.py
```

---

## Security & Documentation

- Security policy & vulnerability reporting: [`SECURITY.md`](SECURITY.md)
- Release history: [`CHANGELOG.md`](CHANGELOG.md)
- Detailed architecture, smart contract, and verification reports: [`docs/reports/`](docs/reports/)
