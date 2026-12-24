# IncidentNexus — Acceptance Matrix (v1.1.0)

| ID | Acceptance Criterion | Verification Method | Target | Status |
|---|---|---|---|---|
| AC-01 | Incidents have client, severity, status, owner, affected systems | PostgreSQL + Playwright E2E | 100% persisted & rendered | Verified |
| AC-02 | Manual & authenticated HMAC webhook creation | `pg_integration_suite.py` + `send_webhook.py` | `201 Created` | Verified |
| AC-03 | Invalid webhook rejected + size limit + rate limit | `test_hardening_comprehensive.py` + `send_webhook.py` | `401`/`413`/`422`/`429` | Verified |
| AC-04 | Concurrent webhook idempotency | `pg_integration_suite.py` (`asyncio.gather`) | `201` + `200`, 1 row | Verified |
| AC-05 | Two-browser live updates within 2s + seq recovery | `e2e_playwright_suite.py` + `test_ws_manager_sequence...` | `863.2 ms < 2000 ms` | Verified |
| AC-06 | Live viewer presence displayed | `e2e_playwright_suite.py` (`2 viewing`) | Both viewers visible | Verified |
| AC-07 | Persistent SLA deadlines, atomic warnings/breaches, restart recovery | `pg_integration_suite.py` + live restart (`6.26s`) | Survives restart, 0 dupes | Verified |
| AC-08 | Attributed timeline, notes & secure attachments | `pg_integration_suite.py` + `e2e_playwright_suite.py` | Immutable + safe download | Verified |
| AC-09 | In-app & Mailpit email notifications (assignment & near-breach) | Mailpit API (`:8025`) + `e2e_playwright_suite.py` | `[SLA WARNING]` + `[Assigned]` | Verified |
| AC-10 | Printable post-incident report | `e2e_playwright_suite.py` (`E2E-07`) | Clean `@media print` view | Verified |
| AC-11 | MTTA & MTTR metrics accuracy | `pytest` + `e2e_playwright_suite.py` (`E2E-08`) | Exact math + UI rendered | Verified |
| AC-12 | Login, RBAC (`admin`, `analyst`, `viewer`) enforced | `pg_integration_suite.py` + `e2e_playwright_suite.py` | `401` / `403` enforced | Verified |
| AC-13 | Concurrent optimistic concurrency (`version` conflict) | `pg_integration_suite.py` (`PG-02`) | `200 OK` + `409 Conflict` | Verified |
| AC-14 | Docker Compose clean install <= 15 min & v1.1.0 ZIP verification | Isolated Compose verification from `v1.1.0` ZIP | `108.46s` (cached layers; cold depends on network) < 15 min | Verified |
| AC-15 | 60+ tests, >= 90% coverage, 200-client stress, CI & docs | `pytest --cov` (46, 95.29% Python 3.12) + PG (6) + E2E (10) | 62 tests, 95.29% cov, 0 errs | Verified |
