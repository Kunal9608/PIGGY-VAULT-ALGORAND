"""PIGGY VAULT V2.0 — Single-Command Launcher (No Docker Required).

Starts PostgreSQL migrations, admin bootstrap, background workers, and the
FastAPI single-origin server (API + Frontend) with live URLs in terminal.
"""
from __future__ import annotations

import asyncio
import sys
import threading
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy import text

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.core.config import settings
from backend.app.database.connection import engine
from backend.app.workers.runner import worker_loop
from scripts.bootstrap_admin import bootstrap_admin


async def _prepare_database_and_admin() -> None:
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception as exc:
        print(f"\n[ALERT] Database FAILED ({type(exc).__name__}: {exc})", flush=True)
        print("Check DATABASE_URL in your root .env and ensure PostgreSQL service is running.", flush=True)
        sys.exit(1)

    alembic_cfg = Config(str(ROOT_DIR / "backend" / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(ROOT_DIR / "backend" / "alembic"))
    await asyncio.to_thread(command.upgrade, alembic_cfg, "head")

    if settings.BOOTSTRAP_ADMIN_EMAIL and settings.BOOTSTRAP_ADMIN_USERNAME:
        await bootstrap_admin(
            settings.BOOTSTRAP_ADMIN_EMAIL,
            settings.BOOTSTRAP_ADMIN_USERNAME,
        )
    print("[OK] Database CONNECTED (schema & admin verified)", flush=True)
    await engine.dispose()


def _start_worker_thread(stop_event: asyncio.Event) -> threading.Thread:
    def _runner() -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(worker_loop("all", stop_event))
        finally:
            loop.close()

    t = threading.Thread(target=_runner, name="piggyvault-workers", daemon=True)
    t.start()
    return t


def main() -> None:
    print("Preparing PostgreSQL database and verifying V2 schema...")
    asyncio.run(_prepare_database_and_admin())

    stop_event = asyncio.Event()
    _start_worker_thread(stop_event)

    display_host = "localhost" if settings.APP_HOST in {"0.0.0.0", "::"} else settings.APP_HOST
    base_url = f"http://{display_host}:{settings.APP_PORT}"

    print("\n" + "=" * 64, flush=True)
    print(f"  {settings.APP_NAME} v{settings.APP_VERSION} ({settings.APP_ENV}) — READY", flush=True)
    print("=" * 64, flush=True)
    print(f"  Live App URL   : {base_url}", flush=True)
    print(f"  Login Page     : {base_url}/login", flush=True)
    print(f"  Register Page  : {base_url}/register", flush=True)
    if not settings.is_production:
        print(f"  API Docs       : {base_url}/api/docs", flush=True)
    print(f"  Health Check   : {base_url}/api/v1/health/live", flush=True)
    print(f"  Algorand Net   : {settings.ALGORAND_NETWORK.upper()}", flush=True)
    print("=" * 64 + "\n", flush=True)

    try:
        uvicorn.run(
            "backend.app.main:app",
            host=settings.APP_HOST,
            port=settings.APP_PORT,
            log_level=settings.LOG_LEVEL.lower(),
        )
    except KeyboardInterrupt:
        pass
    finally:
        stop_event.set()


if __name__ == "__main__":
    main()
