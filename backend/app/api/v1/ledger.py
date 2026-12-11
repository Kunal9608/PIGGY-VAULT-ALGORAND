"""Investor ledger summary and double-entry operational inspection."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.dependencies.auth import AuthContext, get_current_auth
from backend.app.core.constants import VaultStatus
from backend.app.database.session import get_db
from backend.app.models.financial import FinancialTransaction, LedgerEntry
from backend.app.models.wallet_vault import Vault

router = APIRouter(prefix="/ledger", tags=["ledger"])


@router.get("/summary")
async def get_investor_ledger_summary(
    auth: AuthContext = Depends(get_current_auth),
    db: AsyncSession = Depends(get_db),
) -> dict:
    total_saved_microalgo, active_count, completed_count = (await db.execute(
        select(
            func.coalesce(func.sum(Vault.deposited_microalgo).filter(
                Vault.status != VaultStatus.WITHDRAWN.value, Vault.legacy_unverified.is_(False)
            ), 0),
            func.count(Vault.id).filter(Vault.status.in_([
                VaultStatus.ACTIVE.value, VaultStatus.TARGET_REACHED.value, VaultStatus.DEADLINE_REACHED.value
            ])),
            func.count(Vault.id).filter(Vault.status == VaultStatus.WITHDRAWN.value),
        ).where(Vault.user_id == auth.user.id)
    )).one()
    pending_txs = (
        await db.execute(
            select(func.count(FinancialTransaction.id)).where(
                FinancialTransaction.user_id == auth.user.id,
                FinancialTransaction.status.in_(["pending", "submitted"]),
            )
        )
    ).scalar_one()
    return {
        "total_saved_microalgo": int(total_saved_microalgo),
        "active_vaults": active_count,
        "completed_vaults": completed_count,
        "pending_transactions": int(pending_txs or 0),
    }


@router.get("/entries")
async def list_ledger_entries(
    auth: AuthContext = Depends(get_current_auth),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = (
        select(LedgerEntry)
        .join(FinancialTransaction, FinancialTransaction.id == LedgerEntry.transaction_id)
        .where(FinancialTransaction.user_id == auth.user.id)
        .order_by(LedgerEntry.created_at.desc())
        .limit(100)
    )
    rows = (await db.execute(stmt)).scalars().all()
    return {
        "items": [
            {
                "id": str(e.id),
                "transaction_id": str(e.transaction_id),
                "entry_type": e.entry_type,
                "amount_microalgo": e.amount_microalgo,
                "description": e.description,
                "created_at": e.created_at.isoformat(),
            }
            for e in rows
        ]
    }
