# V2 Architecture Report — PIGGY VAULT V2.0.0

## Architecture Overview
- **Single-Origin Web Server (`backend/app/main.py`)**: FastAPI serves `/api/v1/*` APIs and static HTML5/CSS3/ES-module assets from `frontend/` without Vite or Node.js.
- **Database (`backend/app/models/`)**: Normalized 29-table PostgreSQL schema managed via Alembic (`backend/alembic/versions/0001_v2_initial_schema.py`).
- **Real-Time Transport (`backend/app/events/bus.py`, `frontend/js/realtime/sse.js`)**: PostgreSQL `event_outbox` + Redis pub/sub + authorized Server-Sent Events (`/api/v1/events/stream`).
- **Smart Contract (`blockchain/contracts/piggy_vault_v2.py`)**: Immutable TEAL v8 contract using 48-byte isolated boxes.
- **Background Workers (`backend/app/workers/runner.py`)**: Separate modes (`email`, `reconciliation`, `maintenance`, `all`).
