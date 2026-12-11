"""Authorized Server-Sent Events (SSE) stream with missed-event recovery and passive session checks."""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.dependencies.auth import AuthContext, get_current_auth_passive
from backend.app.core.config import settings
from backend.app.database.connection import AsyncSessionLocal
from backend.app.database.session import get_db
from backend.app.events.bus import event_bus
from backend.app.services.auth.service import validate_active_session

router = APIRouter(prefix="/events", tags=["events"])


def _format_sse(event_id: str, event_name: str, data: dict) -> str:
    return f"id: {event_id}\nevent: {event_name}\ndata: {json.dumps(data, default=str)}\n\n"


@router.get("/stream")
async def stream_events(
    request: Request,
    last_event_id_q: int = Query(default=0, alias="lastEventId"),
    last_event_id_h: str | None = Header(default=None, alias="Last-Event-ID"),
    auth: AuthContext = Depends(get_current_auth_passive),
    db: AsyncSession = Depends(get_db),
):
    last_id = int(last_event_id_h) if (last_event_id_h and last_event_id_h.isdigit()) else last_event_id_q
    missed = await event_bus.get_missed_events(
        db,
        user_id=auth.user.id,
        is_admin=auth.is_admin,
        last_event_id=last_id,
    )

    # Streaming responses must not retain a checked-out DB connection.
    await db.commit()
    user_key = str(auth.user.id)
    session_id = str(auth.session.id)
    token = request.cookies.get(settings.SESSION_COOKIE_NAME, "")
    user_queue = await event_bus.subscribe(user_key)
    admin_queue = await event_bus.subscribe("channel:admin") if auth.is_admin else None

    async def event_generator():
        try:
            for item in missed:
                if item["event"] == "session.terminated":
                    continue
                yield _format_sse(item["id"], item["event"], item)
            yield _format_sse("0", "connected", {"user_id": user_key, "is_admin": auth.is_admin})
            while True:
                if await request.is_disconnected():
                    break
                try:
                    item = await asyncio.wait_for(
                        user_queue.get(),
                        timeout=settings.SSE_HEARTBEAT_INTERVAL_SECONDS,
                    )
                    if item["event"] == "session.terminated" and item.get("data", {}).get("new_session_id") == session_id:
                        continue
                    yield _format_sse(item["id"], item["event"], item)
                    if item["event"] == "session.terminated":
                        break
                except asyncio.TimeoutError:
                    # Revalidate using a short-lived session, including cross-process revocations.
                    try:
                        async with AsyncSessionLocal() as check_db:
                            await validate_active_session(check_db, raw_token=token, is_meaningful_activity=False)
                    except Exception:
                        yield _format_sse("0", "session.terminated", {"reason": "session_invalid"})
                        break
                    if admin_queue is not None and not admin_queue.empty():
                        admin_item = admin_queue.get_nowait()
                        yield _format_sse(admin_item["id"], admin_item["event"], admin_item)
                    else:
                        yield ": heartbeat\n\n"
        finally:
            await event_bus.unsubscribe(user_key, user_queue)
            if admin_queue is not None:
                await event_bus.unsubscribe("channel:admin", admin_queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/sync")
async def resync_events(
    since_id: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(get_current_auth_passive),
    db: AsyncSession = Depends(get_db),
) -> dict:
    events = await event_bus.get_missed_events(
        db,
        user_id=auth.user.id,
        is_admin=auth.is_admin,
        last_event_id=since_id,
    )
    return {"events": events}
