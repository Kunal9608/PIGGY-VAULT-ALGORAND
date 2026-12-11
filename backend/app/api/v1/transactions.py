"""Transaction history, independent blockchain confirmation verification, and CSV export."""
from __future__ import annotations

import csv
import io
import uuid

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.dependencies.auth import AuthContext, get_current_auth, require_csrf
from backend.app.database.session import get_db
from backend.app.models.financial import FinancialTransaction
from backend.app.schemas.v1 import ConfirmTxRequest
from backend.app.services.blockchain.tx_engine import confirm_submitted_transaction

router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.get("")
async def list_transactions(
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    auth: AuthContext = Depends(get_current_auth),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(FinancialTransaction).where(FinancialTransaction.user_id == auth.user.id)
    if status:
        stmt = stmt.where(FinancialTransaction.status == status)
    stmt = stmt.order_by(FinancialTransaction.created_at.desc()).limit(limit)
    rows = (await db.execute(stmt)).scalars().all()
    return {
        "items": [
            {
                "id": str(t.id),
                "vault_id": str(t.vault_id) if t.vault_id else None,
                "tx_id": t.tx_id,
                "network": t.network,
                "app_id": t.app_id,
                "wallet_address": t.wallet_address,
                "tx_type": t.tx_type,
                "amount_microalgo": t.amount_microalgo,
                "fee_microalgo": t.fee_microalgo,
                "inr_quote_at_tx": str(t.inr_quote_at_tx) if t.inr_quote_at_tx is not None else None,
                "confirmed_round": t.confirmed_round,
                "status": t.status,
                "created_at": t.created_at.isoformat(),
            }
            for t in rows
        ]
    }


@router.post("/confirm")
async def confirm_transaction(
    payload: ConfirmTxRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
) -> dict:
    tx = await confirm_submitted_transaction(
        db,
        user=auth.user,
        intent_id=uuid.UUID(payload.intent_id),
        tx_id=payload.tx_id.strip(),
        ip_addr=request.client.host if request.client else None,
    )
    return {
        "id": str(tx.id),
        "tx_id": tx.tx_id,
        "status": tx.status,
        "confirmed_round": tx.confirmed_round,
        "amount_microalgo": tx.amount_microalgo,
    }


@router.get("/export.csv")
async def export_transactions_csv(
    auth: AuthContext = Depends(get_current_auth),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(FinancialTransaction)
            .where(FinancialTransaction.user_id == auth.user.id)
            .order_by(FinancialTransaction.created_at.desc())
            .limit(500)
        )
    ).scalars().all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "tx_id", "tx_type", "amount_microalgo", "fee_microalgo", "status", "confirmed_round", "created_at"])
    for r in rows:
        writer.writerow([r.id, r.tx_id or "", r.tx_type, r.amount_microalgo, r.fee_microalgo, r.status, r.confirmed_round or "", r.created_at.isoformat()])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=piggyvault_transactions.csv"},
    )
