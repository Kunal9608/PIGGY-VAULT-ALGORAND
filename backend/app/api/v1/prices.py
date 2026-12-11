"""CoinGecko ALGO/INR price intelligence endpoint."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.database.session import get_db
from backend.app.integrations.coingecko.client import price_service

router = APIRouter(prefix="/prices", tags=["prices"])


@router.get("/algo-inr")
async def get_algo_inr_price(db: AsyncSession = Depends(get_db)) -> dict:
    return await price_service.get_algo_inr_quote(db)
