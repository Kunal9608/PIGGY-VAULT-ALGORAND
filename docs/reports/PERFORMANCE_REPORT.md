# Performance Report

- **Measured Benchmark (`tests/performance/test_latency_benchmark.py`)**:
  - Endpoint: `GET /api/v1/config/public` (100 sequential ASGI requests)
  - Median (`p50`): **0.92 ms**
  - 95th percentile (`p95`): **1.60 ms**
- **Bottleneck Fixed During Testing**: Added a 30-second reconnect backoff cooldown to `RedisManager.get_client()` after observing 4,070ms stalls on Windows TCP connection refusal when Redis was offline.
