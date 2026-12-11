"""Enterprise Admin Dashboard APIs & Brevo Webhook handler (strictly non-custodial)."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, Query, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.dependencies.auth import AuthContext, require_admin, require_step_up
from backend.app.core.constants import AccountStatus, OutboxStatus
from backend.app.core.encryption import decrypt_field
from backend.app.core.exceptions import ForbiddenError, NotFoundError
from backend.app.database.session import get_db
from backend.app.events.bus import event_bus
from backend.app.integrations.algorand.client import algorand_client
from backend.app.integrations.brevo.client import brevo_client
from backend.app.integrations.redis.client import redis_manager
from backend.app.models.auth import AuthSession, User
from backend.app.models.blockchain_ops import ReconciliationFinding, ReconciliationRun
from backend.app.models.comms_audit import (
    AuditLog,
    BackgroundJob,
    EmailDeliveryEvent,
    EmailOutbox,
    SecurityEvent,
)
from backend.app.models.financial import FinancialTransaction
from backend.app.models.wallet_vault import Vault, WalletAccount
from backend.app.schemas.v1 import SuspendUserRequest
from backend.app.services.auth.service import record_audit_log
from backend.app.services.email.outbox import enqueue_email
from backend.app.services.reconciliation.service import run_reconciliation

router = APIRouter(tags=["admin"])


@router.get("/admin/overview")
async def admin_overview(auth: AuthContext = Depends(require_admin), db: AsyncSession = Depends(get_db)) -> dict:
    total_users = (await db.execute(select(func.count(User.id)))).scalar_one()
    active_users = (await db.execute(select(func.count(User.id)).where(User.status == AccountStatus.ACTIVE.value))).scalar_one()
    linked_wallets = (await db.execute(select(func.count(WalletAccount.id)).where(WalletAccount.status == "verified"))).scalar_one()
    active_vaults = (await db.execute(select(func.count(Vault.id)).where(Vault.status != "withdrawn"))).scalar_one()
    confirmed_deposits = (
        await db.execute(
            select(func.count(FinancialTransaction.id)).where(
                FinancialTransaction.tx_type == "deposit",
                FinancialTransaction.status == "confirmed",
            )
        )
    ).scalar_one()
    confirmed_withdrawals = (
        await db.execute(
            select(func.count(FinancialTransaction.id)).where(
                FinancialTransaction.tx_type == "withdraw",
                FinancialTransaction.status == "confirmed",
            )
        )
    ).scalar_one()
    pending_txs = (
        await db.execute(select(func.count(FinancialTransaction.id)).where(FinancialTransaction.status.in_(["pending", "submitted"])))
    ).scalar_one()
    open_findings = (
        await db.execute(select(func.count(ReconciliationFinding.id)).where(ReconciliationFinding.resolution_status == "open"))
    ).scalar_one()

    return {
        "total_users": int(total_users or 0),
        "active_investors": int(active_users or 0),
        "linked_wallets": int(linked_wallets or 0),
        "active_vaults": int(active_vaults or 0),
        "confirmed_deposits": int(confirmed_deposits or 0),
        "confirmed_withdrawals": int(confirmed_withdrawals or 0),
        "pending_transactions": int(pending_txs or 0),
        "open_reconciliation_findings": int(open_findings or 0),
    }


@router.get("/admin/users")
async def admin_list_users(
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(User)
    if status:
        stmt = stmt.where(User.status == status)
    stmt = stmt.order_by(User.created_at.desc()).limit(limit)
    users = (await db.execute(stmt)).scalars().all()
    return {
        "items": [
            {
                "id": str(u.id),
                "username": u.username,
                "email": decrypt_field(u.email_encrypted, aad=str(u.id)),
                "full_name": decrypt_field(u.full_name_encrypted, aad=str(u.id)),
                "status": u.status,
                "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
                "created_at": u.created_at.isoformat(),
            }
            for u in users
        ]
    }


@router.post("/admin/users/{user_id}/suspend")
async def suspend_user(
    user_id: str,
    payload: SuspendUserRequest,
    request: Request,
    auth: AuthContext = Depends(require_step_up),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if not auth.is_admin:
        raise ForbiddenError("Administrator privileges required.")
    uid = uuid.UUID(user_id)
    if uid == auth.user.id:
        raise ForbiddenError("Administrators cannot suspend their own active account.")
    target = (await db.execute(select(User).where(User.id == uid))).scalar_one_or_none()
    if target is None:
        raise NotFoundError("User not found.")

    now = datetime.now(timezone.utc)
    target.status = AccountStatus.SUSPENDED.value
    target.suspended_at = now
    target.suspension_reason = payload.reason

    sessions = (
        await db.execute(select(AuthSession).where(AuthSession.user_id == uid, AuthSession.revoked_at.is_(None)))
    ).scalars().all()
    for s in sessions:
        s.revoked_at = now
        s.revocation_reason = "account_suspended"

    await event_bus.publish(db, user_id=uid, event_type="account.suspended", payload={"reason": payload.reason})
    email_plain = decrypt_field(target.email_encrypted, aad=str(target.id)) or ""
    await enqueue_email(
        db,
        user_id=target.id,
        recipient_email=email_plain,
        template_name="account_suspended",
        subject="PIGGY VAULT Account Suspended",
        priority=1,
        context={"username": target.username, "reason": payload.reason},
    )
    await record_audit_log(
        db,
        actor_user_id=auth.user.id,
        action="admin.user_suspended",
        resource_type="user",
        resource_id=user_id,
        ip_addr=request.client.host if request.client else None,
        details={"reason": payload.reason},
    )
    return {"suspended": True}


@router.post("/admin/users/{user_id}/restore")
async def restore_user(
    user_id: str,
    request: Request,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    uid = uuid.UUID(user_id)
    target = (await db.execute(select(User).where(User.id == uid))).scalar_one_or_none()
    if target is None:
        raise NotFoundError("User not found.")
    target.status = AccountStatus.ACTIVE.value
    target.suspended_at = None
    target.suspension_reason = None
    await record_audit_log(
        db,
        actor_user_id=auth.user.id,
        action="admin.user_restored",
        resource_type="user",
        resource_id=user_id,
        ip_addr=request.client.host if request.client else None,
    )
    return {"restored": True}


@router.get("/admin/vaults")
async def admin_list_vaults(
    limit: int = Query(default=100, ge=1, le=200),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = (await db.execute(select(Vault).order_by(Vault.created_at.desc()).limit(limit))).scalars().all()
    return {
        "items": [
            {
                "id": str(v.id),
                "vault_code": v.vault_code,
                "name": v.name,
                "wallet_address": v.wallet_address,
                "app_id": v.app_id,
                "target_microalgo": v.target_microalgo,
                "deposited_microalgo": v.deposited_microalgo,
                "status": v.status,
                "legacy_unverified": v.legacy_unverified,
            }
            for v in rows
        ]
    }


@router.get("/admin/transactions")
async def admin_list_transactions(
    limit: int = Query(default=100, ge=1, le=200),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = (await db.execute(select(FinancialTransaction).order_by(FinancialTransaction.created_at.desc()).limit(limit))).scalars().all()
    return {
        "items": [
            {
                "id": str(t.id),
                "tx_id": t.tx_id,
                "wallet_address": t.wallet_address,
                "tx_type": t.tx_type,
                "amount_microalgo": t.amount_microalgo,
                "status": t.status,
                "confirmed_round": t.confirmed_round,
                "created_at": t.created_at.isoformat(),
            }
            for t in rows
        ]
    }


@router.get("/admin/reconciliation/runs")
async def admin_reconciliation_runs(
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    runs = (await db.execute(select(ReconciliationRun).order_by(ReconciliationRun.started_at.desc()).limit(20))).scalars().all()
    findings = (await db.execute(select(ReconciliationFinding).order_by(ReconciliationFinding.created_at.desc()).limit(50))).scalars().all()
    return {
        "runs": [
            {
                "id": str(r.id),
                "app_id": r.app_id,
                "status": r.status,
                "checked_vaults": r.checked_vaults,
                "findings_count": r.findings_count,
                "onchain_escrow_microalgo": r.onchain_escrow_microalgo,
                "projected_escrow_microalgo": r.projected_escrow_microalgo,
                "started_at": r.started_at.isoformat(),
            }
            for r in runs
        ],
        "findings": [
            {
                "id": str(f.id),
                "severity": f.severity,
                "finding_type": f.finding_type,
                "description": f.description,
                "resolution_status": f.resolution_status,
                "expected_microalgo": f.expected_microalgo,
                "actual_microalgo": f.actual_microalgo,
            }
            for f in findings
        ],
    }


@router.post("/admin/reconciliation/run")
async def trigger_reconciliation(
    request: Request,
    auth: AuthContext = Depends(require_step_up),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if not auth.is_admin:
        raise ForbiddenError("Administrator privileges required.")
    run = await run_reconciliation(db)
    await record_audit_log(
        db,
        actor_user_id=auth.user.id,
        action="admin.reconciliation_triggered",
        resource_type="reconciliation_run",
        resource_id=str(run.id),
        ip_addr=request.client.host if request.client else None,
    )
    return {"run_id": str(run.id), "findings_count": run.findings_count}


@router.get("/admin/health/diagnostics")
async def admin_diagnostics(
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    redis_ok = await redis_manager.ping()
    algod_ok = await algorand_client.check_algod_health()
    indexer_ok = await algorand_client.check_indexer_health()
    pending_emails = (
        await db.execute(select(func.count(EmailOutbox.id)).where(EmailOutbox.status.in_(["pending", "failed"])))
    ).scalar_one()
    failed_jobs = (
        await db.execute(select(func.count(BackgroundJob.id)).where(BackgroundJob.status.in_(["failed", "dead_letter"])))
    ).scalar_one()
    return {
        "database": "ok",
        "redis": "ok" if redis_ok else "fallback",
        "algod": "ok" if algod_ok else "unreachable",
        "indexer": "ok" if indexer_ok else "unreachable",
        "pending_emails": int(pending_emails or 0),
        "failed_jobs": int(failed_jobs or 0),
    }


@router.get("/admin/audit-logs")
async def admin_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    logs = (await db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit))).scalars().all()
    sec_events = (await db.execute(select(SecurityEvent).order_by(SecurityEvent.created_at.desc()).limit(limit))).scalars().all()
    return {
        "audit_logs": [
            {
                "id": str(a.id),
                "action": a.action,
                "resource_type": a.resource_type,
                "resource_id": a.resource_id,
                "created_at": a.created_at.isoformat(),
            }
            for a in logs
        ],
        "security_events": [
            {
                "id": str(s.id),
                "event_type": s.event_type,
                "severity": s.severity,
                "description": s.description,
                "created_at": s.created_at.isoformat(),
            }
            for s in sec_events
        ],
    }


@router.post("/webhooks/brevo")
async def brevo_webhook(
    request: Request,
    x_sib_signature: str | None = Header(default=None, alias="X-Sib-Signature"),
    authorization: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> dict:
    raw_body = await request.body()
    bearer = authorization.replace("Bearer ", "") if authorization and authorization.startswith("Bearer ") else None
    if not brevo_client.verify_webhook_authenticity(raw_body, x_sib_signature, bearer):
        raise ForbiddenError("Invalid Brevo webhook signature.")

    payload = await request.json()
    msg_id = str(payload.get("message-id") or payload.get("messageId") or "")
    event_type = str(payload.get("event") or "unknown")
    event_id = str(payload.get("id") or f"{msg_id}:{event_type}:{payload.get('ts_event', '')}")

    existing = (await db.execute(select(EmailDeliveryEvent).where(EmailDeliveryEvent.event_id == event_id))).scalar_one_or_none()
    if existing is not None:
        return {"duplicate": True}

    outbox = (await db.execute(select(EmailOutbox).where(EmailOutbox.brevo_message_id == msg_id))).scalar_one_or_none()
    if outbox is not None and event_type.lower() == "delivered":
        outbox.status = OutboxStatus.DELIVERED.value
        outbox.delivered_at = datetime.now(timezone.utc)
    elif outbox is not None and event_type.lower() in {"hard_bounce", "blocked", "invalid_email"}:
        outbox.status = OutboxStatus.DEAD_LETTER.value
        outbox.last_error = f"Brevo webhook: {event_type}"

    db.add(
        EmailDeliveryEvent(
            outbox_id=outbox.id if outbox else None,
            brevo_message_id=msg_id,
            event_id=event_id,
            event_type=event_type,
            payload_json=payload,
        )
    )
    await db.flush()
    return {"accepted": True}
