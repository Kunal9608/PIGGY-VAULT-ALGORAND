"""Algorand wallet ownership challenge, verification, and balance endpoints."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.dependencies.auth import AuthContext, get_current_auth, require_csrf, require_step_up
from backend.app.core.constants import WalletStatus
from backend.app.database.session import get_db
from backend.app.integrations.algorand.client import algorand_client
from backend.app.models.wallet_vault import WalletAccount
from backend.app.schemas.v1 import WalletChallengeRequest, WalletVerifyRequest
from backend.app.services.blockchain.wallet_service import (
    create_wallet_challenge,
    unlink_wallet,
    verify_wallet_ownership,
)

router = APIRouter(prefix="/wallets", tags=["wallets"])


@router.get("")
async def list_wallets(auth: AuthContext = Depends(get_current_auth), db: AsyncSession = Depends(get_db)) -> dict:
    rows = (
        await db.execute(
            select(WalletAccount)
            .where(WalletAccount.user_id == auth.user.id, WalletAccount.status != WalletStatus.UNLINKED.value)
            .order_by(WalletAccount.created_at.desc())
        )
    ).scalars().all()
    items = []
    for w in rows:
        live_balance = w.last_known_balance_microalgo
        try:
            acct = await algorand_client.get_account_info(w.address)
            live_balance = int(acct.get("amount", live_balance))
            w.last_known_balance_microalgo = live_balance
        except Exception:
            pass
        items.append(
            {
                "id": str(w.id),
                "address": w.address,
                "network": w.network,
                "provider": w.provider,
                "status": w.status,
                "is_primary": w.is_primary,
                "balance_microalgo": live_balance,
                "verified_at": w.verified_at.isoformat() if w.verified_at else None,
            }
        )
    return {"items": items}


@router.post("/challenge")
async def request_wallet_challenge(
    payload: WalletChallengeRequest,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
) -> dict:
    ch = await create_wallet_challenge(
        db,
        user=auth.user,
        wallet_address=payload.wallet_address,
        intended_action=payload.intended_action,
    )
    return {
        "challenge_id": str(ch.id),
        "wallet_address": ch.wallet_address,
        "network": ch.network,
        "nonce": ch.nonce,
        "message": ch.challenge_message,
        "expires_at": ch.expires_at.isoformat(),
    }


@router.post("/verify")
async def verify_wallet(
    payload: WalletVerifyRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
) -> dict:
    wallet = await verify_wallet_ownership(
        db,
        user=auth.user,
        challenge_id=payload.challenge_id,
        signature_b64=payload.signature_b64,
        provider=payload.provider,
        ip_addr=request.client.host if request.client else None,
    )
    return {
        "verified": True,
        "wallet": {
            "id": str(wallet.id),
            "address": wallet.address,
            "network": wallet.network,
            "status": wallet.status,
            "balance_microalgo": wallet.last_known_balance_microalgo,
        },
    }


@router.post("/{wallet_id}/unlink")
async def unlink_user_wallet(
    wallet_id: str,
    request: Request,
    auth: AuthContext = Depends(require_step_up),
    db: AsyncSession = Depends(get_db),
) -> dict:
    wallet = await unlink_wallet(
        db,
        user=auth.user,
        wallet_id=uuid.UUID(wallet_id),
        ip_addr=request.client.host if request.client else None,
    )
    return {"unlinked": True, "wallet_id": str(wallet.id)}
