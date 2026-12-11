"""Background worker processes: email outbox, blockchain reconciliation, and maintenance."""
from __future__ import annotations

import asyncio
import signal
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import delete, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

ROOT_DIR = Path(__file__).resolve().parents[3]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.core.config import settings
from backend.app.core.constants import EmailPriority, JobStatus, VaultStatus
from backend.app.core.encryption import decrypt_field
from backend.app.core.logging import logger
from backend.app.database.connection import build_engine
from backend.app.integrations.redis.client import redis_manager
from backend.app.integrations.coingecko.client import price_service
from backend.app.models.auth import AuthChallenge, AuthSession, User, UserSettings
from backend.app.models.comms_audit import BackgroundJob, EmailOutbox, EventOutbox
from backend.app.models.financial import IdempotencyKey
from backend.app.models.wallet_vault import Vault
from backend.app.services.email.outbox import enqueue_email, process_pending_emails
from backend.app.services.reconciliation.service import run_reconciliation


async def run_email_cycle(session_maker: async_sessionmaker[AsyncSession]) -> int:
    async with session_maker() as db:
        count = await process_pending_emails(db, limit=settings.EMAIL_WORKER_CONCURRENCY * 4)
        await db.commit()
        return count


async def run_reconciliation_cycle(session_maker: async_sessionmaker[AsyncSession]) -> int:
    async with session_maker() as db:
        run = await run_reconciliation(db)
        await db.commit()
        return run.findings_count


async def run_maintenance_cycle(session_maker: async_sessionmaker[AsyncSession]) -> dict:
    now = datetime.now(timezone.utc)
    async with session_maker() as db:
        await db.execute(
            update(AuthSession)
            .where(
                AuthSession.revoked_at.is_(None),
                (AuthSession.idle_expires_at < now) | (AuthSession.absolute_expires_at < now),
            )
            .values(revoked_at=now, revocation_reason="expired_by_maintenance")
        )
        await db.execute(delete(AuthChallenge).where(AuthChallenge.expires_at < now - timedelta(hours=24)))
        await db.execute(delete(EventOutbox).where(EventOutbox.expires_at < now))
        await db.execute(delete(IdempotencyKey).where(IdempotencyKey.expires_at < now))

        await db.execute(
            update(BackgroundJob)
            .where(
                BackgroundJob.status == JobStatus.RUNNING.value,
                BackgroundJob.lease_expires_at < now,
            )
            .values(status=JobStatus.PENDING.value, lease_owner=None, lease_expires_at=None)
        )

        soon = now + timedelta(hours=24)
        upcoming_vaults = (
            await db.execute(
                select(Vault, User, UserSettings)
                .join(User, User.id == Vault.user_id)
                .outerjoin(UserSettings, UserSettings.user_id == Vault.user_id)
                .where(
                    Vault.status == VaultStatus.ACTIVE.value,
                    Vault.deadline_at > now,
                    Vault.deadline_at <= soon,
                    Vault.user_id.is_not(None),
                )
            )
        ).all()
        keys = [f"deadline_rem:{v.id}" for v, _, _ in upcoming_vaults]
        existing_keys = set((await db.scalars(select(EmailOutbox.dedup_key).where(EmailOutbox.dedup_key.in_(keys)))).all()) if keys else set()
        for v, u, us in upcoming_vaults:
            if f"deadline_rem:{v.id}" in existing_keys:
                continue
            if u and (us is None or us.deadline_reminders_enabled):
                email_plain = decrypt_field(u.email_encrypted, aad=str(u.id)) or ""
                if email_plain:
                    await enqueue_email(
                        db,
                        user_id=u.id,
                        recipient_email=email_plain,
                        template_name="goal_deadline_reminder",
                        subject=f"Deadline Reminder: {v.name}",
                        priority=EmailPriority.GENERAL,
                        context={
                            "username": u.username,
                            "vault_name": v.name,
                            "deadline_date": v.deadline_at.strftime("%Y-%m-%d %H:%M UTC"),
                        },
                        dedup_key=f"deadline_rem:{v.id}",
                    )
        await db.commit()
    return {"cleaned_at": now.isoformat()}


async def worker_loop(mode: str, stop_event: asyncio.Event) -> None:
    # Dedicated loop-local engine prevents asyncpg cross-event-loop Future errors
    worker_engine = build_engine()
    worker_session_maker = async_sessionmaker(
        bind=worker_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
        autocommit=False,
    )
    logger.info("Worker started in mode=%s", mode, extra={"operation": "worker.start"})
    try:
        async with worker_session_maker() as db:
            await db.execute(text("SELECT 1"))
        logger.info("Worker Database: CONNECTED", extra={"operation": "worker.db"})
    except Exception as exc:
        logger.error("Worker Database: FAILED (%s): %s", type(exc).__name__, exc, extra={"operation": "worker.db"})
    if await redis_manager.ping():
        logger.info("Worker Redis: CONNECTED", extra={"operation": "worker.redis"})
    else:
        logger.warning("Worker Redis: FAILED (local fallback active)", extra={"operation": "worker.redis"})
    async def cycle_loop(name, callback, interval):
        while not stop_event.is_set():
            try:
                await callback(worker_session_maker)
            except Exception as exc:
                logger.error("Worker cycle error (%s): %s", name, type(exc).__name__, extra={"operation": "worker.error"})
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=interval)
            except asyncio.TimeoutError:
                pass

    loops = {
        "email": (run_email_cycle, 1),
        "reconciliation": (run_reconciliation_cycle, settings.ALGORAND_RECONCILIATION_INTERVAL_SECONDS),
        "maintenance": (run_maintenance_cycle, 60),
        "price": (price_service.refresh, settings.PRICE_CACHE_TTL_SECONDS),
    }
    try:
        await asyncio.gather(*(cycle_loop(name, fn, interval)
                               for name, (fn, interval) in loops.items()
                               if mode in {"all", name}))
    finally:
        await worker_engine.dispose()
        logger.info("Worker stopped cleanly (%s)", mode, extra={"operation": "worker.stop"})


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="PIGGY VAULT V2 Background Worker")
    parser.add_argument("--mode", choices=["all", "email", "reconciliation", "maintenance", "price"], default="all")
    args = parser.parse_args()

    stop_event = asyncio.Event()
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    try:
        loop.run_until_complete(worker_loop(args.mode, stop_event))
    except KeyboardInterrupt:
        stop_event.set()
    finally:
        loop.close()


if __name__ == "__main__":
    main()
