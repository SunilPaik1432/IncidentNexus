# IncidentNexus — Functional & Non-Functional Requirements

## 1. Functional Requirements
- **FR-01 Incident Core Model:** Incidents must store `id`, `incident_key` (e.g., `INC-0001`), `title`, `description`, `client_id` (and client name), `severity` (`P1`, `P2`, `P3`, `P4`), `status` (`open`, `acknowledged`, `investigating`, `mitigated`, `resolved`, `closed`), `owner_id`, `affected_systems` (list of strings), `version` (integer for optimistic concurrency), `ack_deadline`, `resolve_deadline`, `acknowledged_at`, `resolved_at`, `sla_ack_warned`, `sla_ack_breached`, `sla_resolve_warned`, `sla_resolve_breached`, `created_at`, `updated_at`.
- **FR-02 Manual & Webhook Creation:**
  - Manual creation via authenticated UI/API (`POST /api/v1/incidents`).
  - Authenticated webhook creation (`POST /api/v1/webhooks/incidents`) using HMAC-SHA256 signature (`X-Webhook-Signature`) + timestamp (`X-Webhook-Timestamp`) + `Idempotency-Key` (or `external_id`). Invalid signatures/timestamps/payloads must be rejected (`401`/`403`/`422`).
- **FR-03 Live Status Board & Filters:** Real-time board with filters for `client`, `severity`, `status`, `owner`, and text search.
- **FR-04 Viewer Presence:** WebSocket-based live presence showing active users viewing the board or a specific incident.
- **FR-05 Persistent SLA Tracking:** Configurable SLA deadlines per severity (e.g., P1: 15m ack / 4h resolve; P2: 30m / 8h; P3: 2h / 24h; P4: 4h / 72h). Near-breach warnings (at 75% elapsed / <=25% remaining) and breaches persisted in PostgreSQL, surviving container/process restarts.
- **FR-06 Attributed Timeline, Notes & Attachments:** Every incident action (created, status change, owner assigned, note added, attachment uploaded, SLA warning/breach) creates an immutable timeline entry attributed to the acting user or system. Notes and file attachments (validated MIME/extension, max 10MB, UUID storage, auth-gated download) are supported.
- **FR-07 In-App & Email Notifications:** Persistent outbox triggers both in-app notifications (delivered via WebSocket + REST `/notifications`) and email notifications (via Mailpit SMTP) on **incident assignment** and **SLA near-breach** (and breach).
- **FR-08 Printable Post-Incident Reports:** Dedicated printable report route (`/incidents/:id/report`) with `@media print` styling containing incident summary, affected systems, SLA performance, timeline, and resolution notes.
- **FR-09 MTTA & MTTR Metrics:** `/api/v1/metrics` and Metrics Dashboard computing Mean Time To Acknowledge (MTTA), Mean Time To Resolve (MTTR), incident counts by severity/status/client, and SLA compliance percentage.
- **FR-10 Authentication & RBAC:** JWT-based login (`/api/v1/auth/login`) with roles:
  - `admin`: Full access (manage users, clients, incidents, webhooks).
  - `analyst`: Create/update incidents, acknowledge, resolve, add notes/attachments, view metrics/reports.
  - `viewer`: Read-only access to board, incidents, metrics, and printable reports.
- **FR-11 Migrations, Seed & Sample Webhook Script:** Alembic migrations run automatically on startup; idempotent demo seed creates demo accounts, clients, SLA policies, and sample incidents; `scripts/send_webhook.py` demonstrates valid and invalid webhook requests.

## 2. Non-Functional & Reliability Requirements
- **NFR-01 Transactional Consistency:** Incident mutations, timeline events, and notification outbox rows commit in the same database transaction.
- **NFR-02 Optimistic Concurrency:** Updates require matching `version`; stale updates return `409 Conflict`.
- **NFR-03 Webhook Idempotency:** Duplicate `Idempotency-Key` / `external_id` returns the existing incident without creating duplicates.
- **NFR-04 Notification Outbox & Retries:** Background dispatcher retries failed deliveries with exponential backoff and records attempts/errors.
- **NFR-05 Security:** No hardcoded secrets in source (env-driven with safe `.env.example`), bcrypt password hashing, CORS restriction, secure attachment headers (`X-Content-Type-Options: nosniff`, `Content-Disposition`), input validation.
- **NFR-06 Observability & Health:** Structured JSON logging; `/health` (liveness) and `/health/ready` (DB readiness).
- **NFR-07 Accessibility & Responsiveness:** Responsive desktop & mobile layout, keyboard navigable controls, ARIA labels, clear error states.
- **NFR-08 Cross-Platform Docker & Clean Install:** Works on Windows and Linux Docker environments; clean install target <= 15 minutes.
