# IncidentNexus — Test Report (v1.1.0)

**Date:** 2026-12-24
**Environment:** Windows 11, Docker Compose (PostgreSQL 16-alpine, Mailpit v1.21, Python 3.12-slim backend, Node 20 / Nginx 1.27 frontend), Host Python 3.14.10, Node v26.15.0

## 1. Backend Automated Suite & Coverage (`pytest --cov=app`)
**Command:** `cd backend; .venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing -q`
**Result:** **44 passed, 0 failed** (`58.17s`)
**Total Backend Coverage:** **94%** (`1430` statements, `81` missed) — critical paths `auth.py` 97%, `deps.py` 97%, `incidents.py` 97%, `webhooks.py` 100%, `security.py` 95%, `rate_limit.py` 94%, `sla_service.py` 97%, `notification_service.py` 93%, `attachment_service.py` 95%, `metrics_service.py` 96%.

## 2. Isolated PostgreSQL 16 Integration & Reliability Suite
**Command:** `docker exec -e PYTHONPATH=/app incidentnexus-backend-1 python /tmp/pg_integration_suite.py` (isolated `incidentnexus_test` DB, dropped on teardown)
**Result:** **6 passed, 0 failed** (`16s`) — verified Alembic `001` + `002` migrations, concurrent optimistic locking (`200` + `409`), concurrent webhook idempotency (`201` + `200`), invalid signature (`401`), attachment validation, SLA restart persistence, and outbox retry backoff.

## 3. Playwright Two-Browser E2E Suite (`127.0.0.1:8090`)
**Command:** `backend\.venv\Scripts\python.exe backend\tests\e2e_playwright_suite.py`
**Result:** **10 passed, 0 failed** (`13s`) — verified viewer RBAC, 6-column Kanban, `2 viewing` presence, two-browser live propagation (**`863.2 ms`** `< 2000 ms`), filters, in-app notifications, Mailpit email delivery, triage/notes/attachments, printable report, MTTA/MTTR metrics, WS reconnect, and `390x844` mobile layout (`scrollWidth=390 <= 390`).

## 4. Failure Injection & Mailpit Near-Breach Verification
- **Live Backend Restart (`docker compose restart backend`):** Recovered `/health/ready` (`{"status":"ready","database":"connected"}`) in **`6.26s`**.
- **Near-Breach Email in Mailpit (`http://127.0.0.1:8025/api/v1/messages`):** Verified `[SLA WARNING] INC-NB-1798082601 Ack SLA near breach (P1)` alongside assignment emails `[IncidentNexus] Assigned: INC-0009 (P1) ...`.
- **DB Interruption (`test_failure_injection_db_interruption_readiness_503`):** `/health/ready` returned `503`.
- **SMTP Failure & Dead-Letter (`test_outbox_dead_letter_reclaim_and_notifications_api`):** Exhausted retries transitioned row to `dead_letter` cleanly.

## 5. Frontend Build
**Command:** `cd frontend; npm.cmd run build`
**Result:** **PASSED** (`tsc -b && vite build`, 1,592 modules, 0 errors).

*Total Automated Tests Across Suites: **60 passed, 0 failed** (44 pytest + 6 PostgreSQL integration + 10 Playwright E2E).*
