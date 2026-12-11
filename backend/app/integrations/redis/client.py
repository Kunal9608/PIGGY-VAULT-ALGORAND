"""Async Redis client with safe fallback cache and distributed pub/sub."""
from __future__ import annotations

import asyncio
import json
import time
from typing import Any, Optional

import redis.asyncio as aioredis

from backend.app.core.config import settings
from backend.app.core.logging import logger


class RedisManager:
    def __init__(self) -> None:
        self._client: Optional[aioredis.Redis] = None
        self._retry_after: float = 0.0
        self._memory_fallback: dict[str, tuple[Any, float]] = {}
        self._rate_fallback: dict[str, list[float]] = {}
        self._lock = asyncio.Lock()

    async def get_client(self) -> Optional[aioredis.Redis]:
        if self._client is not None:
            return self._client
        if not settings.REDIS_URL or time.monotonic() < self._retry_after:
            return None
        try:
            client = aioredis.from_url(
                settings.REDIS_URL,
                socket_connect_timeout=min(settings.REDIS_CONNECT_TIMEOUT, 1),
                decode_responses=True,
            )
            await client.ping()
            self._client = client
            return self._client
        except Exception:
            self._retry_after = time.monotonic() + 30.0
            logger.warning("Redis unavailable; using bounded local fallback", extra={"operation": "redis.connect"})
            return None

    def _prefixed(self, key: str) -> str:
        return f"{settings.REDIS_KEY_PREFIX}:{key}"

    async def ping(self) -> bool:
        client = await self.get_client()
        if client is None:
            return False
        try:
            return bool(await client.ping())
        except Exception:
            self._client = None
            return False

    async def get_json(self, key: str) -> Optional[Any]:
        client = await self.get_client()
        full_key = self._prefixed(key)
        if client is not None:
            try:
                raw = await client.get(full_key)
                return json.loads(raw) if raw else None
            except Exception:
                self._client = None
        async with self._lock:
            item = self._memory_fallback.get(full_key)
            if not item:
                return None
            val, exp = item
            if exp and time.monotonic() > exp:
                self._memory_fallback.pop(full_key, None)
                return None
            return val

    async def set_json(self, key: str, value: Any, ttl_seconds: int) -> None:
        full_key = self._prefixed(key)
        client = await self.get_client()
        if client is not None:
            try:
                await client.set(full_key, json.dumps(value, default=str), ex=ttl_seconds)
                return
            except Exception:
                self._client = None
        async with self._lock:
            if len(self._memory_fallback) > 2000:
                self._memory_fallback.clear()
            self._memory_fallback[full_key] = (value, time.monotonic() + ttl_seconds)

    async def check_rate_limit(self, bucket: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        """Sliding-window rate limit returning (allowed, retry_after_seconds)."""
        full_key = self._prefixed(f"rl:{bucket}")
        now = time.time()
        client = await self.get_client()
        if client is not None:
            try:
                pipe = client.pipeline()
                pipe.zremrangebyscore(full_key, 0, now - window_seconds)
                pipe.zcard(full_key)
                pipe.zadd(full_key, {f"{now}:{id(pipe)}": now})
                pipe.expire(full_key, window_seconds)
                _, current_count, _, _ = await pipe.execute()
                if int(current_count) >= limit:
                    return False, window_seconds
                return True, 0
            except Exception:
                self._client = None

        async with self._lock:
            entries = [t for t in self._rate_fallback.get(full_key, []) if t > now - window_seconds]
            if len(entries) >= limit:
                self._rate_fallback[full_key] = entries
                return False, max(1, int(window_seconds - (now - entries[0])))
            entries.append(now)
            self._rate_fallback[full_key] = entries
            return True, 0

    async def publish_event(self, channel: str, payload: dict) -> None:
        client = await self.get_client()
        if client is not None:
            try:
                await client.publish(self._prefixed(f"events:{channel}"), json.dumps(payload, default=str))
            except Exception:
                self._client = None


redis_manager = RedisManager()
