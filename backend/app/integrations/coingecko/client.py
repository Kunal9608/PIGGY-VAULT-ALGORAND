"""CoinGecko ALGO/INR price intelligence with exact Decimal, Redis cache, and circuit breaker."""
from __future__ import annotations

import time
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

import httpx
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.integrations.redis.client import redis_manager
from backend.app.models.financial import PriceQuote


class CoinGeckoPriceService:
    _consecutive_failures: int = 0
    _circuit_open_until: float = 0.0
    _http: Optional[httpx.AsyncClient] = None

    def _client(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(timeout=httpx.Timeout(2.5, connect=1.5))
        return self._http

    @staticmethod
    def unavailable() -> dict:
        return {"pair": "ALGO/INR", "price_inr": None, "provider": "coingecko",
                "fetched_at": None, "is_stale": True, "unavailable": True,
                "disclaimer": "INR conversion unavailable. Settlement remains in ALGO."}

    async def get_algo_inr_quote(self, db: AsyncSession) -> dict:
        # Never contact the external price provider in an HTTP request or financial transaction.
        cached = await redis_manager.get_json("price:algo:inr")
        if cached:
            if cached.get("unavailable"):
                return cached
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(cached["fetched_at"])).total_seconds()
            if age <= settings.PRICE_MAX_STALE_SECONDS:
                return {**cached, "is_stale": age > settings.PRICE_CACHE_TTL_SECONDS}
        stmt = select(PriceQuote).where(PriceQuote.pair == "ALGO/INR").order_by(desc(PriceQuote.fetched_at)).limit(1)
        last = (await db.execute(stmt)).scalar_one_or_none()
        if last is not None:
            stamp = last.fetched_at
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            age = (datetime.now(timezone.utc) - stamp).total_seconds()
            if age <= settings.PRICE_MAX_STALE_SECONDS:
                return {"pair": "ALGO/INR", "price_inr": str(last.price_inr), "provider": last.provider,
                        "fetched_at": stamp.isoformat(), "is_stale": age > settings.PRICE_CACHE_TTL_SECONDS,
                        "unavailable": False, "disclaimer": "Indicative quote; settlement in ALGO."}
        return self.unavailable()

    async def refresh(self, session_maker) -> None:
        if time.monotonic() < self._circuit_open_until:
            return
        live = await self._fetch_from_coingecko()
        if live is None:
            return
        stamp = datetime.now(timezone.utc)
        async with session_maker() as db:
            db.add(PriceQuote(pair="ALGO/INR", provider="coingecko", price_inr=live,
                              fetched_at=stamp, is_stale=False))
            await db.commit()
        await redis_manager.set_json("price:algo:inr", {
            "pair": "ALGO/INR", "price_inr": str(live), "provider": "coingecko",
            "fetched_at": stamp.isoformat(), "is_stale": False, "unavailable": False,
            "disclaimer": "Indicative quote; settlement in ALGO."
        }, settings.PRICE_MAX_STALE_SECONDS)

    async def _fetch_from_coingecko(self) -> Optional[Decimal]:
        url = "https://api.coingecko.com/api/v3/simple/price"
        headers = {"Accept": "application/json", "User-Agent": "PiggyVaultV2/2.0"}
        if settings.COINGECKO_API_KEY:
            headers["x-cg-demo-api-key"] = settings.COINGECKO_API_KEY
        try:
            resp = await self._client().get(url, params={"ids": "algorand", "vs_currencies": "inr"}, headers=headers)
            if resp.status_code == 429:
                self._trip_circuit(cooldown=60)
                return None
            resp.raise_for_status()
            data = resp.json()
            raw_price = data.get("algorand", {}).get("inr")
            if raw_price is None:
                self._trip_circuit(cooldown=30)
                return None
            self._consecutive_failures = 0
            price = Decimal(str(raw_price))
            return price if price.is_finite() and price > 0 else None
        except Exception as exc:
            logger.warning("CoinGecko fetch failed: %s", type(exc).__name__, extra={"operation": "price.fetch"})
            self._trip_circuit(cooldown=30)
            return None

    def _trip_circuit(self, cooldown: int = 45) -> None:
        self._consecutive_failures += 1
        self._circuit_open_until = time.monotonic() + cooldown


price_service = CoinGeckoPriceService()
