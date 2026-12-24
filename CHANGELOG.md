# Changelog

All notable changes to IncidentNexus are documented in this file.

## [1.1.0] - 2026-12-24
### Added & Hardened
- **Real-Time Event Sequencing & Recovery:** Monotonic `seq` + 500-event ring buffer in `WebSocketManager`, `?since_seq=` / `sync` recovery in `/ws/incidents`, and frontend deduplication/resync in `useIncidentSocket.ts`.
- **Atomic SLA & Outbox Processing:** Conditional SQL flag claiming in `sla_service.py` (prevents duplicate SLA notifications) and atomic outbox job claiming (`processing` + `claimed_at`, stale reclaim, `dead_letter` status) in `notification_service.py`.
- **API & Webhook Hardening:** Sliding-window rate limiting (`429` + `Retry-After`), `256 KB` webhook payload size guard (`413`), and sensitive-field log redaction (`logging.py`).
- **Database Indexes & Operational Metrics:** Migration `002_hardening_indexes_and_outbox.py` adding 5 composite/deadline indexes, plus `/health/metrics` endpoint.
- **CI & Hardening Verification:** GitHub Actions CI (`.github/workflows/ci.yml`), 60 automated tests (94% backend coverage), 200-client stress benchmark, and failure-injection tests.

## [1.0.0] - 2026-12-24
### Added
- Initial production release with FastAPI, PostgreSQL 16, React TypeScript 6-column status Kanban, WebSocket presence, persistent SLAs, Mailpit outbox, printable reports, MTTA/MTTR metrics, and Docker Compose.
