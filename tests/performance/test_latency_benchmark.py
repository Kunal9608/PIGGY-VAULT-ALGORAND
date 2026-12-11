"""Measured Performance Benchmark for PIGGY VAULT V2 API."""
from __future__ import annotations

import statistics
import time

import pytest


@pytest.mark.performance
async def test_api_health_and_config_latency(client):
    latencies_ms = []
    for _ in range(100):
        t0 = time.perf_counter()
        res = await client.get("/api/v1/config/public")
        dt = (time.perf_counter() - t0) * 1000
        assert res.status_code == 200
        latencies_ms.append(dt)

    p50 = statistics.median(latencies_ms)
    p95 = sorted(latencies_ms)[int(0.95 * len(latencies_ms))]
    print(f"\n[PERF] /api/v1/config/public (100 reqs): p50={p50:.2f}ms, p95={p95:.2f}ms")
    assert p95 < 100.0
