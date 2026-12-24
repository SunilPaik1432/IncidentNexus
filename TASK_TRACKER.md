# IncidentNexus — Task Tracker

| ID | Task | Status | Notes |
|---|---|---|---|
| T-01 | Create `MASTER_PLAN.md`, `REQUIREMENTS.md`, `TASK_TRACKER.md`, `ACCEPTANCE_MATRIX.md` | Done | Initialized at project start |
| T-02 | Scaffold backend structure, config, structured logging, DB engine | Done | FastAPI + SQLAlchemy 2.0 async |
| T-03 | Implement ORM models & Alembic initial migration | Done | `001_initial_schema.py` |
| T-04 | Implement Auth (JWT + bcrypt) & RBAC dependencies | Done | `admin`, `analyst`, `viewer` |
| T-05 | Implement Incidents CRUD, optimistic concurrency, timeline & metrics | Done | Atomic SQL `UPDATE ... WHERE version=...` |
| T-06 | Implement HMAC-authenticated idempotent Webhook endpoint | Done | Replay protection + idempotency |
| T-07 | Implement Secure Attachments upload/download | Done | Allowlist, size limit, UUID path |
| T-08 | Implement WebSocket hub, viewer presence & reconnect sync | Done | Board + incident presence |
| T-09 | Implement SLA Monitor & Notification Outbox background workers | Done | Persistent deadlines, Mailpit SMTP + in-app |
| T-10 | Implement idempotent demo seed & sample webhook script | Done | Auto-runs in Docker entrypoint |
| T-11 | Scaffold React TypeScript frontend & Auth/RBAC UI | Done | Vite + TypeScript + Tailwind |
| T-12 | Build Live Status Board, filters, presence & notifications | Done | Reconnect banner & exponential backoff |
| T-13 | Build Incident Detail, timeline, notes, attachments & printable report | Done | `@media print` report view |
| T-14 | Build MTTA/MTTR Metrics Dashboard & responsive mobile polish | Done | Accessible controls & error states |
| T-15 | Configure Docker Compose (Postgres, Mailpit, Backend, Frontend) | Done | Windows & Linux compatible (daemon not running to live-test) |
| T-16 | Write & run Unit, Integration, Security, Concurrency, Restart & Perf tests | Done | 10/10 pytest passed; frontend build passed |
| T-17 | Run Two-Browser E2E live update test (<2s) & SLA restart verification | Partial | Verified via WS two-client & DB restart pytest; browser UI E2E blocked by Docker daemon off |
| T-18 | Write Docs (`README.md`, `ARCHITECTURE.md`, `SECURITY.md`, `CHANGELOG.md`, `BENCHMARK_REPORT.md`, `RELEASE_CHECKLIST.md`, `DEMO_SCRIPT.md`) | Done | All docs written |
| T-19 | Build versioned source ZIP & test extracted release in clean env | Done | `IncidentNexus-v1.0.0.zip` (109,354 B); extracted `docker-compose config` & 10/10 pytest passed |
