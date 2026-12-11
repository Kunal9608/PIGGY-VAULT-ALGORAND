"""PostgreSQL logical restore helper using pg_restore."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.core.config import settings


def restore_database(dump_file: Path) -> None:
    if not dump_file.exists():
        raise FileNotFoundError(dump_file)
    parsed = urlparse(settings.sync_database_url)
    env = os.environ.copy()
    if parsed.password:
        env["PGPASSWORD"] = parsed.password
    cmd = [
        "pg_restore",
        "--clean",
        "--if-exists",
        "-h",
        parsed.hostname or "localhost",
        "-p",
        str(parsed.port or 5432),
        "-U",
        parsed.username or "postgres",
        "-d",
        parsed.path.lstrip("/"),
        str(dump_file),
    ]
    subprocess.run(cmd, env=env, check=True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Restore PIGGY VAULT PostgreSQL backup.")
    parser.add_argument("dump_file", type=Path)
    args = parser.parse_args()
    restore_database(args.dump_file)
    print("Database restored cleanly from:", args.dump_file)
