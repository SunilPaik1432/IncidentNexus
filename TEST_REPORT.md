# IncidentNexus — Test Report

**Date:** 2026-12-24
**Environment:** Windows 11, Docker Compose (PostgreSQL 16-alpine, Mailpit v1.21, Python 3.12-slim backend, Node 20 / Nginx 1.27 frontend), Host Python 3.14.10, Node v26.15.0

## 1. Backend Unit, Integration & WebSocket Suite (`pytest`)
**Command:** `cd backend; .venv\Scripts\python.exe -m pytest -q`
**Result:** **10 passed, 0 failed** (`11.90s`)

## 2. Isolated PostgreSQL 16 Integration & Reliability Suite
**Command:** `docker exec -e PYTHONPATH=/app incidentnexus-backend python /tmp/pg_integration_suite.py` (using isolated `incidentnexus_test` DB, dropped on teardown)
**Result:** **6 passed, 0 failed** (`11s`)
- `PG-01 Auth & RBAC`: PASS (`401` unauth, `403` viewer, `201` analyst)
- `PG-02 Concurrent Optimistic Locking`: PASS (parallel `PATCH` with `version=1` -> `200 OK` + `409 Conflict`)
- `PG-03 Concurrent Webhook Idempotency & Signature Rejection`: PASS (invalid sig `401`; parallel identical webhooks -> `201 Created` + `200 idempotent_replay` with single incident)
- `PG-04 Attachment Validation & Sanitization`: PASS (`.sh` rejected `400`; `../evidence.log` sanitized `201`)
- `PG-05 SLA Boundaries & Restart Recovery`: PASS (near-breach warning & breach persist across `reset_db_engine()`)
- `PG-06 Outbox Retry & Exponential Backoff`: PASS (failed SMTP increments `attempts=1`, `status=pending`, schedules `next_retry_at` in future)

## 3. Playwright Two-Browser E2E Suite (Live Docker Stack at `127.0.0.1:8090`)
**Command:** `backend\.venv\Scripts\python.exe backend\tests\e2e_playwright_suite.py`
**Result:** **10 passed, 0 failed** (`20s`)
- `E2E-01 Viewer RBAC & 6-Column Status Kanban`: PASS
- `E2E-02 Two-Browser Live Viewer Presence (2 viewing)`: PASS
- `E2E-03 Two-Browser Live Create Propagation`: PASS (`967.5 ms` measured; `< 2000 ms` target)
- `E2E-04 Search & Severity Filter`: PASS
- `E2E-05 In-App Notification & Mailpit Email Delivery`: PASS (`+1` email verified via `http://127.0.0.1:8025/api/v1/messages`)
- `E2E-06 Detail Triage, Attributed Note & Attachment Upload`: PASS
- `E2E-07 Printable Post-Incident Report`: PASS
- `E2E-08 MTTA / MTTR Metrics Dashboard`: PASS
- `E2E-09 WebSocket Reconnect & Resync`: PASS
- `E2E-10 Mobile Viewport 390x844`: PASS (`scrollWidth=390 <= clientWidth=390`)

## 4. Mailpit Email Delivery Verification
**Command:** Queried `http://127.0.0.1:8025/api/v1/messages`
**Observed Delivered Emails (Total: 4):**
- `[IncidentNexus] Assigned: INC-0007 (P1) - E2E Live Alert ...` (Assignment notification)
- `[SLA BREACH] INC-0002 Ack SLA breached (P2)` (SLA worker notification)

## 5. Frontend Production Build
**Command:** `cd frontend; npm.cmd run build`
**Result:** **PASSED** (`tsc -b && vite build`, 1,592 modules in `4.16s`, 0 errors).

## 6. Isolated Release ZIP Verification
- **Archive:** `IncidentNexus-v1.0.0.zip` (`119,087` bytes) extracted to `%TEMP%\IncidentNexus_isolated_verify`.
- **Command:** `docker compose -p incidentnexus_verify up --build -d` with `FRONTEND_PORT=18090`, `BACKEND_PORT=18000`, `MAILPIT_UI_PORT=18025` (cached Docker layers).
- **Result:** All 4 containers started and `http://127.0.0.1:18090/health/ready` returned `{"status":"ready","database":"connected"}` in **`89.01s`** (note: uncached cold build will take longer depending on `pip`/`npm` download speed). Torn down cleanly via `docker compose -p incidentnexus_verify down -v`.
