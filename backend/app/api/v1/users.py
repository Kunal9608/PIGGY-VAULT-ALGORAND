"""User profile, settings, and active session inspection."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.dependencies.auth import AuthContext, get_current_auth, require_csrf
from backend.app.core.encryption import decrypt_field
from backend.app.database.session import get_db
from backend.app.models.auth import AuthSession, UserSettings
from backend.app.schemas.v1 import UserSettingsUpdate

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/profile")
async def get_profile(auth: AuthContext = Depends(get_current_auth), db: AsyncSession = Depends(get_db)) -> dict:
    settings_row = (
        await db.execute(select(UserSettings).where(UserSettings.user_id == auth.user.id))
    ).scalar_one_or_none()
    return {
        "id": str(auth.user.id),
        "username": auth.user.username,
        "full_name": decrypt_field(auth.user.full_name_encrypted, aad=str(auth.user.id)),
        "email": decrypt_field(auth.user.email_encrypted, aad=str(auth.user.id)),
        "roles": auth.roles,
        "status": auth.user.status,
        "email_verified_at": auth.user.email_verified_at.isoformat() if auth.user.email_verified_at else None,
        "settings": {
            "theme_preference": settings_row.theme_preference if settings_row else "system",
            "display_currency": settings_row.display_currency if settings_row else "INR",
            "email_notifications_enabled": settings_row.email_notifications_enabled if settings_row else True,
            "deadline_reminders_enabled": settings_row.deadline_reminders_enabled if settings_row else True,
            "security_alerts_enabled": settings_row.security_alerts_enabled if settings_row else True,
        },
    }


@router.patch("/settings")
async def update_settings(
    payload: UserSettingsUpdate,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
) -> dict:
    row = (await db.execute(select(UserSettings).where(UserSettings.user_id == auth.user.id))).scalar_one_or_none()
    if row is None:
        row = UserSettings(user_id=auth.user.id)
        db.add(row)
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(row, field, value)
    await db.flush()
    return {"updated": True}


@router.get("/sessions")
async def list_sessions(auth: AuthContext = Depends(get_current_auth), db: AsyncSession = Depends(get_db)) -> dict:
    rows = (
        await db.execute(
            select(AuthSession)
            .where(AuthSession.user_id == auth.user.id)
            .order_by(AuthSession.created_at.desc())
            .limit(10)
        )
    ).scalars().all()
    return {
        "items": [
            {
                "id": str(s.id),
                "is_current": s.id == auth.session.id,
                "device_label": s.device_label,
                "created_at": s.created_at.isoformat(),
                "last_activity_at": s.last_activity_at.isoformat(),
                "idle_expires_at": s.idle_expires_at.isoformat(),
                "revoked_at": s.revoked_at.isoformat() if s.revoked_at else None,
                "revocation_reason": s.revocation_reason,
            }
            for s in rows
        ]
    }
