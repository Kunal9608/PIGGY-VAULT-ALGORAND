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

    async def get_algo_inr_quote(self, db: AsyncSession) -> dict:
        cached = await redis_manager.get_json("price:algo:inr")
        if cached and not cached.get("is_stale"):
            return cached

        now = time.monotonic()
        if now >= self._circuit_open_until:
            live = await self._fetch_from_coingecko()
            if live is not None:
                fetched_at = datetime.now(timezone.utc)
                quote = PriceQuote(
                    pair="ALGO/INR",
                    provider="coingecko",
                    price_inr=live,
                    fetched_at=fetched_at,
                    is_stale=False,
                )
                db.add(quote)
                await db.flush()
                payload = {
                    "pair": "ALGO/INR",
                    "price_inr": str(live),
                    "provider": "coingecko",
                    "fetched_at": fetched_at.isoformat(),
                    "is_stale": False,
                    "unavailable": False,
                    "disclaimer": "INR value is an indicative quote; blockchain settlement occurs strictly in ALGO.",
                }
                await redis_manager.set_json("price:algo:inr", payload, settings.PRICE_CACHE_TTL_SECONDS)
                return payload

        # Fallback to last known persisted quote within PRICE_MAX_STALE_SECONDS (never fabricate)
        stmt = select(PriceQuote).where(PriceQuote.pair == "ALGO/INR").order_by(desc(PriceQuote.fetched_at)).limit(1)
        last_quote = (await db.execute(stmt)).scalar_one_or_none()
        if last_quote is not None:
            age = (datetime.now(timezone.utc) - last_quote.fetched_at).total_seconds()
            if age <= settings.PRICE_MAX_STALE_SECONDS:
                return {
                    "pair": "ALGO/INR",
                    "price_inr": str(last_quote.price_inr),
                    "provider": last_quote.provider,
                    "fetched_at": last_quote.fetched_at.isoformat(),
                    "is_stale": True,
                    "unavailable": False,
                    "disclaimer": "Showing last verified quote (live feed temporarily delayed).",
                }

        unavailable_payload = {
            "pair": "ALGO/INR",
            "price_inr": None,
            "provider": "coingecko",
            "fetched_at": None,
            "is_stale": True,
            "unavailable": True,
            "disclaimer": "INR conversion temporarily unavailable. Blockchain operations remain available in ALGO.",
        }
        await redis_manager.set_json("price:algo:inr", unavailable_payload, 30)
        return unavailable_payload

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
            return Decimal(str(raw_price))
        except Exception as exc:
            logger.warning("CoinGecko fetch failed: %s", type(exc).__name__, extra={"operation": "price.fetch"})
            self._trip_circuit(cooldown=30)
            return None

    def _trip_circuit(self, cooldown: int = 45) -> None:
        self._consecutive_failures += 1
        self._circuit_open_until = time.monotonic() + cooldown


price_service = CoinGeckoPriceService()
