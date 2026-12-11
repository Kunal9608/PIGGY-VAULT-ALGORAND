"""Production preflight verification script."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from sqlalchemy import text

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.core.config import settings
from backend.app.database.connection import engine
from backend.app.integrations.algorand.client import algorand_client
from backend.app.integrations.redis.client import redis_manager


async def run_preflight() -> int:
    failures = 0
    print(f"Preflight: {settings.APP_NAME} v{settings.APP_VERSION} env={settings.APP_ENV}")

    # 1. Artifacts & Frontend
    required_paths = [
        ROOT_DIR / "frontend" / "index.html",
        ROOT_DIR / "frontend" / "vendor" / "algorand" / "algosdk.esm.js",
        ROOT_DIR / "frontend" / "vendor" / "pera-wallet" / "pera-wallet-connect.esm.js",
        ROOT_DIR / "blockchain" / "artifacts" / "piggy_vault_v2_approval.teal",
        ROOT_DIR / "blockchain" / "artifacts" / "piggy_vault_v2_clear.teal",
    ]
    for p in required_paths:
        if not p.exists():
            print(f"[FAIL] Missing artifact: {p}")
            failures += 1
        else:
            print(f"[PASS] Artifact present: {p.relative_to(ROOT_DIR)}")

    # 2. PostgreSQL
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        print("[PASS] PostgreSQL connection verified")
    except Exception as exc:
        print(f"[FAIL] PostgreSQL unreachable: {type(exc).__name__}")
        failures += 1

    # 3. Redis
    if await redis_manager.ping():
        print("[PASS] Redis connection verified")
    else:
        print("[WARN] Redis unreachable (fallback active)")

    # 4. Algorand Algod
    if await algorand_client.check_algod_health():
        print(f"[PASS] Algorand Algod reachable ({settings.ALGORAND_NETWORK})")
    else:
        print("[WARN] Algorand Algod unreachable")

    return 1 if failures > 0 else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(run_preflight()))
