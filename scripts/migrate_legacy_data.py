"""Legacy SQLite (V1) to PostgreSQL (V2) migration utility with dry-run & unverified isolation."""
from __future__ import annotations

import asyncio
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from decimal import ROUND_DOWN, Decimal
from pathlib import Path
from typing import Any

from algosdk import encoding
from sqlalchemy import select

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.core.config import settings
from backend.app.core.constants import MICROALGO_PER_ALGO, VaultStatus
from backend.app.database.connection import AsyncSessionLocal
from backend.app.models.wallet_vault import Vault


def read_legacy_sqlite_goals(sqlite_path: Path) -> list[dict[str, Any]]:
    if not sqlite_path.exists():
        raise FileNotFoundError(f"Legacy SQLite file not found: {sqlite_path}")
    conn = sqlite3.connect(str(sqlite_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            "SELECT id, wallet_address, goal_name, target_inr, target_algo, deadline, deposited_algo, status FROM goals"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def map_legacy_goal_row(row: dict[str, Any], legacy_app_id: int) -> dict[str, Any]:
    wallet = str(row["wallet_address"]).strip()
    if not encoding.is_valid_address(wallet):
        raise ValueError(f"Invalid Algorand address in legacy row id={row['id']}")

    target_algo_dec = Decimal(str(row["target_algo"]))
    deposited_algo_dec = Decimal(str(row["deposited_algo"]))
    target_micro = max(1, int((target_algo_dec * MICROALGO_PER_ALGO).to_integral_value(rounding=ROUND_DOWN)))
    deposited_micro = max(0, int((deposited_algo_dec * MICROALGO_PER_ALGO).to_integral_value(rounding=ROUND_DOWN)))

    pk = encoding.decode_address(wallet)
    box_key = pk + str(row["goal_name"]).encode("utf-8")
    vault_code = f"LEG-{row['id']}-{hashlib.sha256(box_key).hexdigest()[:8].upper()}"

    return {
        "wallet_address": wallet,
        "app_id": legacy_app_id,
        "network": "testnet",
        "vault_code": vault_code,
        "box_key_hex": box_key.hex(),
        "name": str(row["goal_name"]).strip(),
        "target_inr_snapshot": Decimal(str(row["target_inr"])),
        "target_microalgo": target_micro,
        "deposited_microalgo": deposited_micro,
        "deadline_at": datetime.fromtimestamp(int(row["deadline"]), tz=timezone.utc),
        "status": VaultStatus.REQUIRES_RECONCILIATION.value,
        "is_legacy": True,
        "legacy_unverified": True,
    }


async def run_migration(sqlite_path: Path, *, dry_run: bool = True) -> dict[str, Any]:
    raw_rows = read_legacy_sqlite_goals(sqlite_path)
    mapped = [map_legacy_goal_row(r, settings.ALGORAND_LEGACY_APP_ID) for r in raw_rows]

    summary = {
        "dry_run": dry_run,
        "source_rows": len(raw_rows),
        "imported": 0,
        "duplicates_skipped": 0,
        "items": [{"vault_code": m["vault_code"], "wallet_address": m["wallet_address"], "status": m["status"]} for m in mapped],
    }

    if dry_run:
        return summary

    async with AsyncSessionLocal() as db:
        try:
            for m in mapped:
                existing = (
                    await db.execute(
                        select(Vault).where(
                            Vault.box_key_hex == m["box_key_hex"],
                            Vault.app_id == m["app_id"],
                        )
                    )
                ).scalar_one_or_none()
                if existing is not None:
                    summary["duplicates_skipped"] += 1
                    continue
                db.add(Vault(**m))
                summary["imported"] += 1
            await db.commit()
        except Exception:
            await db.rollback()
            raise
    return summary


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Migrate legacy V1 SQLite goals to V2 PostgreSQL safely.")
    parser.add_argument("--sqlite-path", required=True, help="Path to archived legacy piggybank.db")
    parser.add_argument("--dry-run", action="store_true", help="Validate and preview without modifying PostgreSQL")
    args = parser.parse_args()

    result = asyncio.run(run_migration(Path(args.sqlite_path), dry_run=args.dry_run))
    print(json.dumps(result, indent=2, default=str))
