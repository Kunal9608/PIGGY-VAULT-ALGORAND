"""Priority-aware durable email outbox with encrypted transient OTP payloads."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.core.constants import EmailPriority, OutboxStatus
from backend.app.core.encryption import (
    decrypt_field,
    decrypt_otp_outbox_payload,
    encrypt_field,
    encrypt_otp_outbox_payload,
)
from backend.app.integrations.brevo.client import brevo_client
from backend.app.models.auth import AuthChallenge
from backend.app.models.comms_audit import EmailOutbox


async def enqueue_email(
    db: AsyncSession,
    *,
    user_id: Optional[uuid.UUID],
    recipient_email: str,
    template_name: str,
    subject: str,
    priority: EmailPriority,
    context: dict[str, Any],
    dedup_key: Optional[str] = None,
    expires_at: Optional[datetime] = None,
    otp_plaintext: Optional[str] = None,
) -> EmailOutbox:
    outbox_id = uuid.uuid4()
    sanitized_context = {k: v for k, v in context.items() if k != "otp_code"}
    payload_dict: dict[str, Any] = {"context": sanitized_context}
    if otp_plaintext:
        payload_dict["otp_enc"] = encrypt_otp_outbox_payload(otp_plaintext, str(outbox_id))

    item = EmailOutbox(
        id=outbox_id,
        user_id=user_id,
        recipient_email_encrypted=encrypt_field(recipient_email, aad=str(outbox_id)) or "",
        template_name=template_name,
        subject=subject,
        priority=int(priority),
        payload_encrypted=encrypt_field(json.dumps(payload_dict), aad=str(outbox_id)),
        dedup_key=dedup_key,
        status=OutboxStatus.PENDING.value,
        max_attempts=1 if priority == EmailPriority.CRITICAL_OTP else settings.EMAIL_MAX_RETRIES,
        expires_at=expires_at,
        next_retry_at=datetime.now(timezone.utc),
    )
    db.add(item)
    await db.flush()
    return item


async def dispatch_outbox_item(db: AsyncSession, item: EmailOutbox) -> bool:
    """Attempt delivery via Brevo and erase any transient OTP payload immediately after."""
    now = datetime.now(timezone.utc)
    if item.expires_at and now > item.expires_at:
        item.status = OutboxStatus.CANCELLED.value
        item.payload_encrypted = None
        item.last_error = "Expired before dispatch."
        await db.flush()
        return False

    if item.priority == int(EmailPriority.CRITICAL_OTP) and item.dedup_key and item.dedup_key.startswith("otp:"):
        challenge = await db.get(AuthChallenge, uuid.UUID(item.dedup_key[4:]))
        if challenge is None or challenge.invalidated_at is not None or challenge.consumed_at is not None:
            item.status = OutboxStatus.CANCELLED.value
            item.payload_encrypted = None
            await db.flush()
            return False

    to_email = decrypt_field(item.recipient_email_encrypted, aad=str(item.id)) or ""
    raw_payload = decrypt_field(item.payload_encrypted, aad=str(item.id)) if item.payload_encrypted else "{}"
    payload_dict = json.loads(raw_payload or "{}")
    ctx = dict(payload_dict.get("context") or {})

    if "otp_enc" in payload_dict and payload_dict["otp_enc"]:
        ctx["otp_code"] = decrypt_otp_outbox_payload(payload_dict["otp_enc"], str(item.id))

    html = brevo_client.render_template(item.template_name, {"subject": item.subject, **ctx})
    item.attempts += 1
    accepted, msg_id, err = await brevo_client.send_transactional_email(
        to_email=to_email,
        to_name=ctx.get("username", ""),
        subject=item.subject,
        html_content=html,
        tags=[item.template_name, f"p{item.priority}"],
    )

    # Erase transient OTP ciphertext unconditionally after attempt
    if "otp_enc" in payload_dict:
        item.payload_encrypted = None

    if accepted:
        # Accepted by provider API; final 'delivered' awaits Brevo webhook
        item.status = OutboxStatus.SENT.value
        item.brevo_message_id = msg_id
        item.sent_at = now
        item.last_error = None
        await db.flush()
        return True

    item.last_error = (err or "Send failed")[:250]
    if item.priority == int(EmailPriority.CRITICAL_OTP) or item.attempts >= item.max_attempts:
        item.status = OutboxStatus.DEAD_LETTER.value
    else:
        backoff = settings.JOB_RETRY_BASE_SECONDS * (2 ** (item.attempts - 1))
        item.status = OutboxStatus.FAILED.value
        item.next_retry_at = now + timedelta(seconds=backoff)
    await db.flush()
    return False


async def process_pending_emails(db: AsyncSession, limit: int = 20) -> int:
    now = datetime.now(timezone.utc)
    stmt = (
        select(EmailOutbox)
        .where(
            EmailOutbox.status.in_([OutboxStatus.PENDING.value, OutboxStatus.FAILED.value]),
            (EmailOutbox.next_retry_at.is_(None)) | (EmailOutbox.next_retry_at <= now),
        )
        .order_by(EmailOutbox.priority.asc(), EmailOutbox.created_at.asc())
        .limit(limit)
        .with_for_update(skip_locked=True)
    )
    items = (await db.execute(stmt)).scalars().all()
    sent_count = 0
    for item in items:
        if await dispatch_outbox_item(db, item):
            sent_count += 1
    return sent_count
