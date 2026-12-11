"""Durable real-time event bus backed by PostgreSQL EventOutbox, Redis pub/sub, and local SSE queues."""
from __future__ import annotations

import asyncio
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.integrations.redis.client import redis_manager
from backend.app.models.comms_audit import EventOutbox


class RealtimeEventBus:
    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def publish(
        self,
        db: AsyncSession,
        *,
        user_id: Optional[uuid.UUID],
        event_type: str,
        payload: dict[str, Any],
        channel: str = "user",
    ) -> EventOutbox:
        expires_at = datetime.now(timezone.utc) + timedelta(days=settings.EVENT_RETENTION_DAYS)
        record = EventOutbox(
            user_id=user_id,
            channel=channel,
            event_type=event_type,
            payload_json=payload,
            expires_at=expires_at,
        )
        db.add(record)
        await db.flush()

        envelope = {
            "id": str(record.sequence_no),
            "event": event_type,
            "channel": channel,
            "user_id": str(user_id) if user_id else None,
            "data": payload,
            "timestamp": record.created_at.isoformat(),
        }
        target_key = str(user_id) if user_id else f"channel:{channel}"
        await redis_manager.publish_event(target_key, envelope)
        await self._fanout_local(target_key, envelope)
        if channel == "admin":
            await self._fanout_local("channel:admin", envelope)
        return record

    async def _fanout_local(self, key: str, envelope: dict[str, Any]) -> None:
        async with self._lock:
            queues = list(self._subscribers.get(key, ()))
        for q in queues:
            if q.full():
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                q.put_nowait(envelope)
            except asyncio.QueueFull:
                pass

    async def subscribe(self, key: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=100)
        async with self._lock:
            self._subscribers[key].add(q)
        return q

    async def unsubscribe(self, key: str, q: asyncio.Queue) -> None:
        async with self._lock:
            self._subscribers[key].discard(q)
            if not self._subscribers[key]:
                self._subscribers.pop(key, None)

    async def get_missed_events(
        self,
        db: AsyncSession,
        *,
        user_id: uuid.UUID,
        is_admin: bool,
        last_event_id: int,
    ) -> list[dict[str, Any]]:
        stmt = select(EventOutbox).where(EventOutbox.sequence_no > last_event_id)
        if is_admin:
            stmt = stmt.where((EventOutbox.user_id == user_id) | (EventOutbox.channel == "admin"))
        else:
            stmt = stmt.where(EventOutbox.user_id == user_id)
        stmt = stmt.order_by(EventOutbox.sequence_no.asc()).limit(100)
        rows = (await db.execute(stmt)).scalars().all()
        return [
            {
                "id": str(r.sequence_no),
                "event": r.event_type,
                "channel": r.channel,
                "user_id": str(r.user_id) if r.user_id else None,
                "data": r.payload_json,
                "timestamp": r.created_at.isoformat(),
            }
            for r in rows
        ]


event_bus = RealtimeEventBus()
