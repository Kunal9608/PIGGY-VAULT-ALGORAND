"""Rotate AES-256-GCM encrypted user & outbox columns to the active ENCRYPTION_KEY_VERSION."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from sqlalchemy import select

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.core.encryption import decrypt_field, encrypt_field, needs_key_rotation
from backend.app.database.connection import AsyncSessionLocal
from backend.app.models.auth import User


async def rotate_keys(dry_run: bool = True) -> int:
    rotated = 0
    async with AsyncSessionLocal() as db:
        users = (await db.execute(select(User))).scalars().all()
        for u in users:
            changed = False
            if needs_key_rotation(u.email_encrypted):
                plain = decrypt_field(u.email_encrypted, aad=str(u.id))
                if not dry_run:
                    u.email_encrypted = encrypt_field(plain, aad=str(u.id)) or ""
                changed = True
            if needs_key_rotation(u.full_name_encrypted):
                plain_name = decrypt_field(u.full_name_encrypted, aad=str(u.id))
                if not dry_run:
                    u.full_name_encrypted = encrypt_field(plain_name, aad=str(u.id)) or ""
                changed = True
            if changed:
                rotated += 1
        if not dry_run:
            await db.commit()
    return rotated


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Rotate encrypted PII columns to current key version.")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    count = asyncio.run(rotate_keys(dry_run=not args.apply))
    print(f"Records {'rotated' if args.apply else 'eligible for rotation'}: {count}")
