"""Protected bootstrap script to provision an initial Administrator account (passwordless)."""
from __future__ import annotations

import asyncio
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.core.config import settings
from backend.app.core.constants import AccountStatus, UserRole
from backend.app.core.encryption import compute_blind_index, encrypt_field
from backend.app.database.connection import AsyncSessionLocal
from backend.app.models.auth import Role, User, UserRoleAssignment, UserSettings


async def bootstrap_admin(email: str, username: str, full_name: str = "Platform Administrator") -> uuid.UUID:
    norm_email = email.strip().lower()
    norm_username = username.strip().lower()
    email_bidx = compute_blind_index(norm_email, namespace="email")

    async with AsyncSessionLocal() as db:
        existing = (
            await db.execute(
                select(User).where((User.email_blind_index == email_bidx) | (User.username_normalized == norm_username))
            )
        ).scalar_one_or_none()

        admin_role = (await db.execute(select(Role).where(Role.name == UserRole.ADMIN.value))).scalar_one_or_none()
        if admin_role is None:
            admin_role = Role(name=UserRole.ADMIN.value, description="Platform operations administrator")
            db.add(admin_role)
            await db.flush()

        if existing is None:
            uid = uuid.uuid4()
            now = datetime.now(timezone.utc)
            user = User(
                id=uid,
                username=username.strip(),
                username_normalized=norm_username,
                email_encrypted=encrypt_field(norm_email, aad=str(uid)) or "",
                email_blind_index=email_bidx,
                full_name_encrypted=encrypt_field(full_name, aad=str(uid)) or "",
                status=AccountStatus.ACTIVE.value,
                email_verified_at=now,
                terms_accepted_at=now,
                privacy_accepted_at=now,
            )
            db.add(user)
            db.add(UserSettings(user_id=uid))
            await db.flush()
        else:
            user = existing
            user.status = AccountStatus.ACTIVE.value

        has_role = (
            await db.execute(
                select(UserRoleAssignment).where(
                    UserRoleAssignment.user_id == user.id,
                    UserRoleAssignment.role_id == admin_role.id,
                )
            )
        ).scalar_one_or_none()
        if has_role is None:
            db.add(UserRoleAssignment(user_id=user.id, role_id=admin_role.id))

        await db.commit()
        return user.id


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Bootstrap PIGGY VAULT V2 Administrator")
    parser.add_argument("--email", default=settings.BOOTSTRAP_ADMIN_EMAIL)
    parser.add_argument("--username", default=settings.BOOTSTRAP_ADMIN_USERNAME)
    parser.add_argument("--full-name", default="Platform Administrator")
    args = parser.parse_args()

    if not args.email or not args.username:
        print("Provide --email and --username or set BOOTSTRAP_ADMIN_EMAIL / BOOTSTRAP_ADMIN_USERNAME in root .env.")
        sys.exit(1)

    uid = asyncio.run(bootstrap_admin(args.email, args.username, args.full_name))
    print(f"Administrator ready (user_id={uid}). Sign in via /login using email OTP.")
