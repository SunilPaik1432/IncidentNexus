"""Bounded concurrency & WebSocket performance benchmark against live Docker stack."""

import asyncio
import os
import statistics
import time

import httpx

BASE_URL = os.getenv("PERF_BASE_URL", "http://127.0.0.1:8090")


def percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    k = (len(sorted_vals) - 1) * (pct / 100.0)
    f = int(k)
    c = min(f + 1, len(sorted_vals) - 1)
    return sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)


async def run_tier(concurrency: int, token: str) -> dict:
    headers = {"Authorization": f"Bearer {token}"}
    latencies: list[float] = []
    errors = 0

    limits = httpx.Limits(max_connections=concurrency + 10, max_keepalive_connections=concurrency)
    async with httpx.AsyncClient(base_url=BASE_URL, limits=limits, timeout=15.0) as client:
        async def one_call(idx: int):
            nonlocal errors
            path = "/api/v1/incidents" if idx % 2 == 0 else "/api/v1/metrics"
            t0 = time.perf_counter()
            try:
                r = await client.get(path, headers=headers)
                if r.status_code != 200:
                    errors += 1
            except Exception:
                errors += 1
            latencies.append((time.perf_counter() - t0) * 1000.0)

        t_start = time.perf_counter()
        await asyncio.gather(*(one_call(i) for i in range(concurrency)))
        total_s = time.perf_counter() - t_start

    latencies.sort()
    return {
        "concurrency": concurrency,
        "total_s": round(total_s, 3),
        "rps": round(concurrency / total_s, 2) if total_s > 0 else 0,
        "p50_ms": round(percentile(latencies, 50), 2),
        "p95_ms": round(percentile(latencies, 95), 2),
        "p99_ms": round(percentile(latencies, 99), 2),
        "mean_ms": round(statistics.mean(latencies), 2),
        "errors": errors,
    }


async def main() -> None:
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=10.0) as client:
        r = await client.post(
            "/api/v1/auth/login",
            json={"email": "analyst@incidentnexus.dev", "password": "Analyst123!"},
        )
        r.raise_for_status()
        token = r.json()["access_token"]

    for tier in (10, 50, 100, 200):
        res = await run_tier(tier, token)
        print(
            f"[PERF c={res['concurrency']:3d}] total={res['total_s']}s rps={res['rps']} "
            f"p50={res['p50_ms']}ms p95={res['p95_ms']}ms p99={res['p99_ms']}ms errors={res['errors']}"
        )


if __name__ == "__main__":
    asyncio.run(main())
