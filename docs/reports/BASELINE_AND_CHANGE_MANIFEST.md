# Baseline Audit & Change Manifest — PIGGY VAULT V1 → V2.0.0

**Audit Date:** 2026-12-11  
**Branch:** `v2-enterprise` (branched from `main` @ `f31cc23`)  
**Legacy Repository:** `https://github.com/Kunal9608/PIGGY-VAULT-ALGORAND`

---

## 1. Legacy Inventory & Observed State

| Component | Legacy Path(s) | Technology | Status / Findings |
|---|---|---|---|
| Frontend | `client/index.html`, `client/app.js`, `client/style.css`, `client/vite.config.js`, `client/run_frontend.py` | Vite 5 + Vanilla JS + `@perawallet/connect` + `algosdk` | `node_modules` committed in Git; unsafe `innerHTML` with unescaped `g.goal_name`; inline `onclick`; `prompt()`/`alert()` dialogs; no authentication; trusts client-supplied wallet & tx outcome without confirmation check. |
| Backend | `server/server.js`, `server/database.js`, `server/package.json` | Node.js + Express 4 + SQLite3 | Unauthenticated REST endpoints (`/api/goals/:wallet`, `/api/create-goal`, `/api/update-deposit`, `/api/withdraw`); open CORS; accepts client-reported deposits/withdrawals without blockchain verification; no rate limiting, CSRF, or audit logging; `node_modules` committed in Git. |
| Database | `server/piggybank.db` | SQLite 3 | Single table `goals` using `REAL` floats for `target_inr`, `target_algo`, `deposited_algo`; no foreign keys, ledger, idempotency, or ACID reconciliation. |
| Smart Contract | `contract/contract.py`, `contract/deploy.py`, `contract/approval.teal`, `contract/clear.teal` | PyTeal v8 (TEAL 8) | Unconstrained `UpdateApplication` and `DeleteApplication` by creator; arbitrary-length box names (`sender + goal_name`); missing `RekeyTo == ZeroAddress` and `CloseRemainderTo == ZeroAddress` guards; missing positive amount checks (`amount > 0`, `target > 0`); missing group size check (`Global.group_size() == 2`); missing inner txn fee pooling / MBR accounting; `BoxDelete` does not refund MBR separately from principal. |

---

## 2. Legacy On-Chain Assets & Liabilities Check (Algorand Testnet)

- **Legacy App ID:** `757858796` (verified live on `https://testnet-api.algonode.cloud/v2/applications/757858796`)
- **Creator Address:** `DPQUPYYFAO3652AJVKYMIEJDH6YXH3VF7MGI2DEIOREYUYJNINM7ID62EE`
- **Creation Round / TxID:** Round `61872272` (`SSEUTTFHQ2HEBTX2RV3C4VWTIOVHIMZY2YREDGVRCXJGKAGHPIRA`)
- **Active On-Chain Boxes:** `0` (`{"boxes":[]}` returned by Algod `/v2/applications/757858796/boxes`)
- **Legacy SQLite Row Count (`server/piggybank.db`):** `1` row (`id=1`, `wallet_address=DPQUPYYFAO3652AJVKYMIEJDH6YXH3VF7MGI2DEIOREYUYJNINM7ID62EE`, `goal_name='bike'`, `target_inr=20.0`, `target_algo=2.5380710659898478`, `deadline=1775347200`, `deposited_algo=2.0`, `status='active'`).
- **Discrepancy Detected:** Legacy SQLite records `2.0 ALGO` deposited for `'bike'`, while on-chain box storage on Testnet App `757858796` currently shows `0` boxes. Per V2 policy, legacy records must be imported as **unverified** (`requires_reconciliation`) and never treated as verified balances until reconciled against Algorand.

---

## 3. Baseline Change Manifest (Planned V2 Transformation)

1. **Preserve Legacy Contract Source:** Archived to `blockchain/contracts/legacy/` (`contract.py`, `deploy.py`, `approval.teal`, `clear.teal`). Legacy App `757858796` is not overwritten or deleted.
2. **Remove Obsolete Stack:** Remove `client/`, `server/`, `contract/`, root `package.json`, `package-lock.json`, and committed `node_modules/` / `piggybank.db` from active source tree after vendor SDK packaging and legacy migration baseline capture.
3. **Introduce Enterprise V2 Structure:**
   - `frontend/` — Native HTML5/CSS3/ES-module FinTech UI served directly by FastAPI (zero Vite/Node.js).
   - `backend/` — FastAPI + Async SQLAlchemy 2.x + PostgreSQL + Alembic + Redis + Brevo + structured JSON logging.
   - `blockchain/` — Hardened `piggy_vault_v2.py` smart contract, compiled artifacts, deployment & simulation scripts, invariant tests.
   - `scripts/` — Admin bootstrap, secret generation, SQLite-to-PostgreSQL migration (`--dry-run` + rollback), backup/restore, key rotation, production preflight.
   - `infrastructure/` & root deployment (`Dockerfile`, `docker-compose.yml`, `render.yaml`, `.github/workflows/`).
   - `tests/` & `docs/reports/` — Comprehensive test suites and verification reports.
