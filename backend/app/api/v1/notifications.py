"""Notification feed and read-state management."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.dependencies.auth import AuthContext, get_current_auth, require_csrf
from backend.app.database.session import get_db
from backend.app.models.comms_audit import Notification

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
async def list_notifications(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=30, ge=1, le=100),
    auth: AuthContext = Depends(get_current_auth),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(Notification).where(Notification.user_id == auth.user.id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    stmt = stmt.order_by(Notification.created_at.desc()).limit(limit)
    rows = (await db.execute(stmt)).scalars().all()
    unread_count = (
        await db.execute(
            select(func.count(Notification.id)).where(
                Notification.user_id == auth.user.id,
                Notification.is_read.is_(False),
            )
        )
    ).scalar_one()
    return {
        "unread_count": int(unread_count or 0),
        "items": [
            {
                "id": str(n.id),
                "category": n.category,
                "title": n.title,
                "body": n.body,
                "severity": n.severity,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in rows
        ],
    }


@router.post("/{notification_id}/read")
async def mark_read(
    notification_id: str,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
) -> dict:
    nid = uuid.UUID(notification_id)
    await db.execute(
        update(Notification)
        .where(Notification.id == nid, Notification.user_id == auth.user.id)
        .values(is_read=True, read_at=datetime.now(timezone.utc))
    )
    return {"marked_read": True}


@router.post("/read-all")
async def mark_all_read(
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await db.execute(
        update(Notification)
        .where(Notification.user_id == auth.user.id, Notification.is_read.is_(False))
        .values(is_read=True, read_at=datetime.now(timezone.utc))
    )
    return {"marked_all_read": True}
