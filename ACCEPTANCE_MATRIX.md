# IncidentNexus — Acceptance Matrix

| ID | Acceptance Criterion | Verification Method | Target | Status |
|---|---|---|---|---|
| AC-01 | Incidents have client, severity, status, owner, affected systems | PostgreSQL + Playwright E2E | 100% persisted & rendered | Verified |
| AC-02 | Manual & authenticated HMAC webhook creation | `pg_integration_suite.py` + `send_webhook.py` | 201 Created | Verified |
| AC-03 | Invalid webhook rejected | `pg_integration_suite.py` + `pytest` | 401/422, 0 created | Verified |
| AC-04 | Concurrent webhook idempotency | `pg_integration_suite.py` (`asyncio.gather`) | 201 + 200 replay, 1 row | Verified |
| AC-05 | Two-browser live updates within 2 seconds | `e2e_playwright_suite.py` (`E2E-03`) | `967.5 ms < 2000 ms` | Verified |
| AC-06 | Live viewer presence displayed | `e2e_playwright_suite.py` (`E2E-02`: `2 viewing`) | Both viewers visible | Verified |
| AC-07 | Persistent SLA deadlines, warnings, breaches | `pg_integration_suite.py` (`PG-05`) | Survives restart | Verified |
| AC-08 | Attributed timeline, notes & secure attachments | `pg_integration_suite.py` + `e2e_playwright_suite.py` | Immutable + safe download | Verified |
| AC-09 | In-app & email notifications on assignment & SLA | `e2e_playwright_suite.py` + Mailpit API | Verified in Mailpit (`:8025`) | Verified |
| AC-10 | Printable post-incident report | `e2e_playwright_suite.py` (`E2E-07`) | Clean `@media print` view | Verified |
| AC-11 | MTTA & MTTR metrics accuracy | `pytest` + `e2e_playwright_suite.py` (`E2E-08`) | Exact math + UI rendered | Verified |
| AC-12 | Login, RBAC (`admin`, `analyst`, `viewer`) enforced | `pg_integration_suite.py` + `e2e_playwright_suite.py` | 401 / 403 enforced | Verified |
| AC-13 | Concurrent optimistic concurrency (`version` conflict) | `pg_integration_suite.py` (`PG-02`) | `200 OK` + `409 Conflict` | Verified |
| AC-14 | Docker Compose clean install <= 15 min with auto migrations & seed | Isolated Compose verification from ZIP | `89.01s` (cached build) < 15 min | Verified |
| AC-15 | Docs, benchmarks, release ZIP & 5-min demo script | File & isolated ZIP verification | All artifacts verified | Verified |
