# IncidentNexus — Benchmark Report

**Date:** 2026-12-24
**Target:** Live Docker Stack (`http://127.0.0.1:8090` Nginx -> FastAPI -> PostgreSQL 16)

## 1. Bounded Concurrency Benchmark (`perf_benchmark_suite.py`)
Mixed `GET /api/v1/incidents` and `GET /api/v1/metrics` workload:

| Concurrent Clients | Total Time | Throughput | p50 Latency | p95 Latency | p99 Latency | Errors |
|---|---|---|---|---|---|---|
| **10** | `0.165 s` | `60.56 req/s` | `140.62 ms` | `159.22 ms` | `159.38 ms` | `0` |
| **50** | `0.756 s` | `66.17 req/s` | `686.15 ms` | `721.11 ms` | `721.43 ms` | `0` |
| **100** | `0.828 s` | `120.74 req/s` | `600.54 ms` | `745.78 ms` | `754.27 ms` | `0` |

## 2. Real-Time WebSocket & Two-Browser Propagation
- **Playwright Two-Browser E2E (`e2e_playwright_suite.py`):** Incident created in Browser A appeared in Browser B's Kanban board in **`967.5 ms`** (target `< 2000 ms`).
- **In-Process ASGI Benchmark (`pytest`):** 15 incident creations avg `22.71 ms` (max `48.44 ms`), list `10.51 ms`, metrics `13.79 ms`.
