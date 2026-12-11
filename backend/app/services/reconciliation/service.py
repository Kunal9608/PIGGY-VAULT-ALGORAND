"""Blockchain reconciliation engine comparing PostgreSQL projections with Algorand state."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.core.constants import TxStatus, VaultStatus
from backend.app.core.exceptions import ValidationError
from backend.app.events.bus import event_bus
from backend.app.integrations.algorand.client import algorand_client
from backend.app.models.blockchain_ops import (
    BlockchainSyncState,
    ReconciliationFinding,
    ReconciliationRun,
)
from backend.app.models.financial import FinancialTransaction, TransactionIntent
from backend.app.models.wallet_vault import Vault
from backend.app.services.blockchain.tx_engine import apply_confirmed_transaction, verify_indexer_confirmation


async def run_reconciliation(db: AsyncSession, *, app_id: Optional[int] = None) -> ReconciliationRun:
    target_app_id = app_id or settings.ALGORAND_V2_APP_ID or settings.ALGORAND_LEGACY_APP_ID
    now = datetime.now(timezone.utc)
    run = ReconciliationRun(
        network=settings.ALGORAND_NETWORK,
        app_id=target_app_id,
        started_at=now,
        status="running",
    )
    db.add(run)
    await db.flush()

    findings: list[ReconciliationFinding] = []

    # 1. Inspect pending transactions and settle confirmed ones
    pending_txs = (
        await db.execute(
            select(FinancialTransaction).where(
                FinancialTransaction.app_id == target_app_id,
                FinancialTransaction.status.in_([TxStatus.PENDING.value, TxStatus.SUBMITTED.value]),
            )
        )
    ).scalars().all()

    intent_ids = {ptx.intent_id for ptx in pending_txs if ptx.intent_id}
    intents = {i.id: i for i in (await db.scalars(select(TransactionIntent).where(
        TransactionIntent.id.in_(intent_ids)
    ))).all()} if intent_ids else {}
    for ptx in pending_txs:
        run.checked_transactions += 1
        if not ptx.tx_id:
            continue
        chain_tx = await algorand_client.get_indexer_transaction(ptx.tx_id)
        if chain_tx and chain_tx.get("confirmed-round", 0) > 0:
            intent = intents.get(ptx.intent_id)
            try:
                if intent is None or intent.user_id != ptx.user_id or intent.vault_id != ptx.vault_id:
                    raise ValidationError("Missing or mismatched intent.")
                confirmed_round = verify_indexer_confirmation(intent, ptx.tx_id, chain_tx)
            except ValidationError:
                findings.append(ReconciliationFinding(run_id=run.id, vault_id=ptx.vault_id,
                    severity="critical", finding_type="unverified_transaction_intent",
                    description="Transaction confirmation rejected: stored intent mismatch."))
                continue
            # Serialize settlement against the HTTP confirmation handler.
            await db.execute(select(TransactionIntent.id).where(TransactionIntent.id == intent.id).with_for_update())
            await db.refresh(ptx)
            already = await db.scalar(select(FinancialTransaction.id).where(
                FinancialTransaction.intent_id == intent.id,
                FinancialTransaction.status == TxStatus.CONFIRMED.value,
            ).limit(1))
            if already is None:
                await apply_confirmed_transaction(db, fin_tx=ptx, intent=intent, confirmed_round=confirmed_round)

    # 2. Flag legacy unverified records or mismatches against on-chain boxes
    vaults = (
        await db.execute(select(Vault).where(Vault.app_id == target_app_id))
    ).scalars().all()
    run.checked_vaults = len(vaults)

    projected_escrow = 0
    for v in vaults:
        if v.legacy_unverified:
            findings.append(
                ReconciliationFinding(
                    run_id=run.id,
                    vault_id=v.id,
                    severity="high",
                    finding_type="legacy_unverified_balance",
                    expected_microalgo=v.deposited_microalgo,
                    actual_microalgo=0,
                    description=f"Legacy vault '{v.name}' ({v.wallet_address}) has unverified off-chain balance pending on-chain box check.",
                )
            )
            continue
        if v.status not in {VaultStatus.WITHDRAWN.value, VaultStatus.DRAFT.value, VaultStatus.CREATION_PENDING.value}:
            projected_escrow += v.deposited_microalgo + v.mbr_reserved_microalgo

    # 3. Inspect actual application escrow balance
    onchain_escrow = 0
    try:
        app_addr = algorand_client.app_address(target_app_id)
        acct = await algorand_client.get_account_info(app_addr)
        onchain_escrow = int(acct.get("amount", 0))
    except Exception:
        onchain_escrow = 0

    if onchain_escrow < projected_escrow:
        findings.append(
            ReconciliationFinding(
                run_id=run.id,
                severity="critical",
                finding_type="escrow_liquidity_shortfall",
                expected_microalgo=projected_escrow,
                actual_microalgo=onchain_escrow,
                description="On-chain application escrow balance is lower than PostgreSQL projected liabilities.",
            )
        )

    for f in findings:
        db.add(f)

    sync_state = (
        await db.execute(
            select(BlockchainSyncState).where(
                BlockchainSyncState.app_id == target_app_id,
                BlockchainSyncState.network == settings.ALGORAND_NETWORK,
            )
        )
    ).scalar_one_or_none()
    if sync_state is None:
        sync_state = BlockchainSyncState(
            app_id=target_app_id,
            network=settings.ALGORAND_NETWORK,
            last_synced_at=datetime.now(timezone.utc),
            status="healthy" if not findings else "discrepancy_detected",
        )
        db.add(sync_state)
    else:
        sync_state.last_synced_at = datetime.now(timezone.utc)
        sync_state.status = "healthy" if not findings else "discrepancy_detected"

    run.completed_at = datetime.now(timezone.utc)
    run.status = "completed"
    run.findings_count = len(findings)
    run.onchain_escrow_microalgo = onchain_escrow
    run.projected_escrow_microalgo = projected_escrow
    run.summary_json = {
        "checked_vaults": run.checked_vaults,
        "checked_transactions": run.checked_transactions,
        "findings_count": run.findings_count,
    }
    await db.flush()

    if findings:
        await event_bus.publish(
            db,
            user_id=None,
            channel="admin",
            event_type="reconciliation.alert",
            payload={
                "run_id": str(run.id),
                "app_id": target_app_id,
                "findings_count": len(findings),
            },
        )
    return run
