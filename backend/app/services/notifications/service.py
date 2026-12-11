"""Unified notification persistence and real-time SSE emission."""
from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.events.bus import event_bus
from backend.app.models.comms_audit import Notification


async def create_notification(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    category: str,
    title: str,
    body: str,
    severity: str = "info",
    metadata: Optional[dict[str, Any]] = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        category=category,
        title=title[:160],
        body=body,
        severity=severity,
        metadata_json=metadata or {},
    )
    db.add(notif)
    await db.flush()
    await event_bus.publish(
        db,
        user_id=user_id,
        event_type="notification.created",
        payload={
            "id": str(notif.id),
            "category": notif.category,
            "title": notif.title,
            "body": notif.body,
            "severity": notif.severity,
            "created_at": notif.created_at.isoformat(),
        },
    )
    return notif
