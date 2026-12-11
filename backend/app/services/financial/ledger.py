"""Balanced operational double-entry ledger for verified blockchain movements."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.financial import FinancialTransaction, LedgerAccount, LedgerEntry


async def get_or_create_ledger_account(
    db: AsyncSession,
    *,
    code: str,
    name: str,
    account_type: str,
    user_id: uuid.UUID | None = None,
    vault_id: uuid.UUID | None = None,
) -> LedgerAccount:
    acct = (await db.execute(select(LedgerAccount).where(LedgerAccount.code == code))).scalar_one_or_none()
    if acct is not None:
        return acct
    acct = LedgerAccount(
        code=code,
        name=name,
        account_type=account_type,
        user_id=user_id,
        vault_id=vault_id,
    )
    db.add(acct)
    await db.flush()
    return acct


async def record_verified_deposit_ledger(
    db: AsyncSession,
    *,
    tx: FinancialTransaction,
    vault_id: uuid.UUID,
    user_id: uuid.UUID,
) -> LedgerEntry:
    escrow_asset = await get_or_create_ledger_account(
        db,
        code=f"asset:algorand:escrow:{tx.app_id}",
        name=f"Algorand App {tx.app_id} Escrow Asset",
        account_type="asset",
    )
    vault_liability = await get_or_create_ledger_account(
        db,
        code=f"liability:vault:{vault_id}",
        name=f"Vault Principal Liability {vault_id}",
        account_type="liability",
        user_id=user_id,
        vault_id=vault_id,
    )
    entry = LedgerEntry(
        transaction_id=tx.id,
        debit_account_id=escrow_asset.id,
        credit_account_id=vault_liability.id,
        amount_microalgo=tx.amount_microalgo,
        entry_type="deposit",
        description=f"Verified deposit {tx.tx_id}",
    )
    db.add(entry)
    await db.flush()
    return entry


async def record_verified_withdrawal_ledger(
    db: AsyncSession,
    *,
    tx: FinancialTransaction,
    vault_id: uuid.UUID,
    user_id: uuid.UUID,
) -> LedgerEntry:
    escrow_asset = await get_or_create_ledger_account(
        db,
        code=f"asset:algorand:escrow:{tx.app_id}",
        name=f"Algorand App {tx.app_id} Escrow Asset",
        account_type="asset",
    )
    vault_liability = await get_or_create_ledger_account(
        db,
        code=f"liability:vault:{vault_id}",
        name=f"Vault Principal Liability {vault_id}",
        account_type="liability",
        user_id=user_id,
        vault_id=vault_id,
    )
    entry = LedgerEntry(
        transaction_id=tx.id,
        debit_account_id=vault_liability.id,
        credit_account_id=escrow_asset.id,
        amount_microalgo=tx.amount_microalgo,
        entry_type="withdraw",
        description=f"Verified withdrawal {tx.tx_id}",
    )
    db.add(entry)
    await db.flush()
    return entry
