"""Investor savings vaults & transaction intent endpoints."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.dependencies.auth import AuthContext, get_current_auth, require_csrf, require_step_up
from backend.app.core.config import settings
from backend.app.core.constants import VaultStatus
from backend.app.core.exceptions import NotFoundError, RateLimitError
from backend.app.database.session import get_db
from backend.app.integrations.redis.client import redis_manager
from backend.app.models.wallet_vault import Vault, VaultEvent
from backend.app.schemas.v1 import CreateVaultIntentRequest, DepositIntentRequest, WithdrawIntentRequest
from backend.app.services.blockchain.tx_engine import (
    create_deposit_intent,
    create_vault_and_intent,
    create_withdraw_intent,
)

router = APIRouter(prefix="/vaults", tags=["vaults"])


def _serialize_vault(v: Vault) -> dict:
    now = datetime.now(timezone.utc)
    eligible = (
        v.status != VaultStatus.WITHDRAWN.value
        and not v.legacy_unverified
        and v.deposited_microalgo > 0
        and (v.deposited_microalgo >= v.target_microalgo or now >= v.deadline_at)
    )
    return {
        "id": str(v.id),
        "vault_code": v.vault_code,
        "wallet_address": v.wallet_address,
        "app_id": v.app_id,
        "network": v.network,
        "name": v.name,
        "category": v.category,
        "icon_name": v.icon_name,
        "description": v.description,
        "display_currency": v.display_currency,
        "target_inr_snapshot": str(v.target_inr_snapshot) if v.target_inr_snapshot is not None else None,
        "target_microalgo": v.target_microalgo,
        "deposited_microalgo": v.deposited_microalgo,
        "mbr_reserved_microalgo": v.mbr_reserved_microalgo,
        "deadline_at": v.deadline_at.isoformat(),
        "status": v.status,
        "is_legacy": v.is_legacy,
        "legacy_unverified": v.legacy_unverified,
        "eligible_for_withdrawal": eligible,
        "created_at": v.created_at.isoformat(),
    }


@router.get("")
async def list_vaults(
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    auth: AuthContext = Depends(get_current_auth),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(Vault).where(Vault.user_id == auth.user.id)
    if status:
        stmt = stmt.where(Vault.status == status)
    stmt = stmt.order_by(Vault.created_at.desc()).limit(limit)
    rows = (await db.execute(stmt)).scalars().all()
    return {"items": [_serialize_vault(v) for v in rows]}


@router.get("/{vault_id}")
async def get_vault(
    vault_id: str,
    auth: AuthContext = Depends(get_current_auth),
    db: AsyncSession = Depends(get_db),
) -> dict:
    vid = uuid.UUID(vault_id)
    vault = (await db.execute(select(Vault).where(Vault.id == vid, Vault.user_id == auth.user.id))).scalar_one_or_none()
    if vault is None:
        raise NotFoundError("Vault not found.")
    events = (
        await db.execute(select(VaultEvent).where(VaultEvent.vault_id == vid).order_by(VaultEvent.created_at.desc()).limit(25))
    ).scalars().all()
    data = _serialize_vault(vault)
    data["events"] = [
        {
            "id": str(e.id),
            "event_type": e.event_type,
            "tx_id": e.tx_id,
            "amount_microalgo": e.amount_microalgo,
            "confirmed_round": e.confirmed_round,
            "created_at": e.created_at.isoformat(),
        }
        for e in events
    ]
    return data


@router.post("/intents/create")
async def create_vault_intent(
    payload: CreateVaultIntentRequest,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
) -> dict:
    allowed, retry_after = await redis_manager.check_rate_limit(
        f"fin:{auth.user.id}", settings.FINANCIAL_RATE_LIMIT_PER_MINUTE, 60
    )
    if not allowed:
        raise RateLimitError("Financial rate limit reached.", retry_after=retry_after)

    vault, intent = await create_vault_and_intent(
        db,
        user=auth.user,
        wallet_address=payload.wallet_address,
        name=payload.name,
        category=payload.category,
        icon_name=payload.icon_name,
        description=payload.description,
        display_currency=payload.display_currency,
        target_microalgo=payload.target_microalgo,
        target_inr_snapshot=payload.target_inr_snapshot,
        deadline_at=payload.deadline_at,
        idempotency_key=payload.idempotency_key,
    )
    return {
        "vault": _serialize_vault(vault),
        "intent": {
            "id": str(intent.id),
            "tx_type": intent.tx_type,
            "app_id": intent.app_id,
            "network": intent.network,
            "mbr_microalgo": intent.mbr_microalgo,
            "fee_microalgo": intent.fee_microalgo,
            "expected_group_id": intent.expected_group_id,
            "unsigned_txns": intent.unsigned_txns_json,
            "expires_at": intent.expires_at.isoformat(),
        },
    }


@router.post("/{vault_id}/intents/deposit")
async def create_vault_deposit_intent(
    vault_id: str,
    payload: DepositIntentRequest,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
) -> dict:
    allowed, retry_after = await redis_manager.check_rate_limit(
        f"fin:{auth.user.id}", settings.FINANCIAL_RATE_LIMIT_PER_MINUTE, 60
    )
    if not allowed:
        raise RateLimitError("Financial rate limit reached.", retry_after=retry_after)

    intent = await create_deposit_intent(
        db,
        user=auth.user,
        vault_id=uuid.UUID(vault_id),
        amount_microalgo=payload.amount_microalgo,
        idempotency_key=payload.idempotency_key,
    )
    return {
        "intent": {
            "id": str(intent.id),
            "vault_id": str(intent.vault_id),
            "tx_type": intent.tx_type,
            "amount_microalgo": intent.amount_microalgo,
            "fee_microalgo": intent.fee_microalgo,
            "expected_group_id": intent.expected_group_id,
            "unsigned_txns": intent.unsigned_txns_json,
            "expires_at": intent.expires_at.isoformat(),
        }
    }


@router.post("/{vault_id}/intents/withdraw")
async def create_vault_withdraw_intent(
    vault_id: str,
    payload: WithdrawIntentRequest,
    auth: AuthContext = Depends(require_step_up),
    db: AsyncSession = Depends(get_db),
) -> dict:
    allowed, retry_after = await redis_manager.check_rate_limit(
        f"fin:{auth.user.id}", settings.FINANCIAL_RATE_LIMIT_PER_MINUTE, 60
    )
    if not allowed:
        raise RateLimitError("Financial rate limit reached.", retry_after=retry_after)

    intent = await create_withdraw_intent(
        db,
        user=auth.user,
        vault_id=uuid.UUID(vault_id),
        idempotency_key=payload.idempotency_key,
    )
    return {
        "intent": {
            "id": str(intent.id),
            "vault_id": str(intent.vault_id),
            "tx_type": intent.tx_type,
            "amount_microalgo": intent.amount_microalgo,
            "mbr_microalgo": intent.mbr_microalgo,
            "fee_microalgo": intent.fee_microalgo,
            "unsigned_txns": intent.unsigned_txns_json,
            "expires_at": intent.expires_at.isoformat(),
        }
    }
