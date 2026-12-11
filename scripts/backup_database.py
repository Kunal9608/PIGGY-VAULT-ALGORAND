"""PostgreSQL logical backup helper using pg_dump."""
from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.core.config import settings


def backup_database(output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    parsed = urlparse(settings.sync_database_url)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    target = output_dir / f"piggyvault_{ts}.dump"
    env = os.environ.copy()
    if parsed.password:
        env["PGPASSWORD"] = parsed.password
    cmd = [
        "pg_dump",
        "-Fc",
        "-h",
        parsed.hostname or "localhost",
        "-p",
        str(parsed.port or 5432),
        "-U",
        parsed.username or "postgres",
        "-d",
        parsed.path.lstrip("/"),
        "-f",
        str(target),
    ]
    subprocess.run(cmd, env=env, check=True)
    return target


if __name__ == "__main__":
    out = backup_database(ROOT_DIR / "backups")
    print("Database backup written to:", out)
