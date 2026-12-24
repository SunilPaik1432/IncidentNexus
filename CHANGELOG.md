# Changelog

All notable changes to IncidentNexus are documented in this file.

## [1.0.0] - 2026-12-24
### Added
- **Core SOC Platform:** FastAPI + PostgreSQL 16 + React TypeScript + WebSocket + Mailpit architecture.
- **Status-Wise Kanban Board:** Responsive 6-column lifecycle Kanban (`open`, `acknowledged`, `investigating`, `mitigated`, `resolved`, `closed`) with Kanban/List toggle, client/severity/status/search filters, quick status transitions, and mobile layout.
- **Incident Lifecycle & Security:** Manual creation and HMAC-SHA256 authenticated, idempotent webhook ingestion (`POST /api/v1/webhooks/incidents`), atomic optimistic concurrency (`version` -> `409 Conflict`), and RBAC (`admin`, `analyst`, `viewer`).
- **Persistent SLA Engine & Outbox:** Configurable Ack & Resolve deadlines per severity, persistent near-breach warnings (`75%` elapsed) and breaches surviving restarts, and transactional notification outbox delivering in-app WebSocket alerts and Mailpit SMTP emails with retry backoff.
- **Timeline, Attachments, Metrics & Reports:** Attributed immutable timeline, analyst notes, validated file uploads/downloads, MTTA/MTTR dashboard, and `@media print` Post-Incident Reports.
- **Deployment & Tooling:** Localhost-bound Docker Compose (default frontend port `8090`), `.dockerignore` files, `scripts/preflight_ports.py`, and `scripts/send_webhook.py`.
