# IncidentNexus — Benchmark Report (v1.1.0)

**Date:** 2026-12-24
**Target:** Live Docker Stack (`http://127.0.0.1:8090` Nginx -> FastAPI -> PostgreSQL 16 with `002_hardening_indexes`)

## 1. Bounded Stress Test (10, 50, 100, 200 Concurrent Clients)
**Command:** `backend\.venv\Scripts\python.exe backend\tests\perf_benchmark_suite.py`
Workload: Mixed `GET /api/v1/incidents` and `GET /api/v1/metrics`

| Concurrent Clients | Total Time | Throughput | p50 Latency | p95 Latency | p99 Latency | Errors |
|---|---|---|---|---|---|---|
| **10** | `0.196 s` | `51.13 req/s` | `177.20 ms` | `189.92 ms` | `190.02 ms` | `0` |
| **50** | `0.552 s` | `90.52 req/s` | `469.17 ms` | `534.20 ms` | `535.22 ms` | `0` |
| **100** | `0.839 s` | `119.21 req/s` | `598.81 ms` | `751.22 ms` | `757.80 ms` | `0` |
| **200** | `1.754 s` | `114.05 req/s` | `938.52 ms` | `1527.77 ms` | `1575.18 ms` | `0` |

## 2. Real-Time WebSocket Propagation
- **Playwright Two-Browser E2E (`e2e_playwright_suite.py`):** **`863.2 ms`** end-to-end from Browser A `Create Incident` click to Browser B Kanban render (`< 2000 ms` target).
