# IncidentNexus — Master Plan

**Version:** 1.0.0
**Target:** CEHPOINT Full-Stack Developer Intern Assessment
**Workspace:** `D:\Sunil-Resume-Projects\IncidentNexus`

---

## 1. Vision & Scope
IncidentNexus is a production-quality Security Operations Center (SOC) incident management platform enabling analysts, SOC leads, and administrators to intake, triage, collaborate on, and resolve security incidents with real-time situational awareness, persistent SLA tracking, attributed timelines, and auditable post-incident reporting.

## 2. Technology Stack (Pinned & Compatible)
- **Backend:** Python 3.12 (Docker) / 3.11+, FastAPI, SQLAlchemy 2.0 (async with `asyncpg`), Alembic, Pydantic v2, PyJWT, `bcrypt`, `aiosmtplib`, `httpx`, `structlog`.
- **Database:** PostgreSQL 16 (Alpine).
- **Frontend:** React 18, TypeScript 5, Vite 6, Tailwind CSS v3 (or clean modular CSS + Lucide icons), React Router v6.
- **Real-time:** Native FastAPI WebSockets with room/board presence, heartbeat/ping-pong, and exponential-backoff client reconnect + state resync.
- **Email / Dev SMTP:** Mailpit (`axllent/mailpit`) with SMTP (1025) and Web UI (8025).
- **Containerization:** Docker Compose (`postgres`, `mailpit`, `backend`, `frontend` via Nginx reverse proxy).
- **Testing:** `pytest`, `pytest-asyncio`, `httpx`, Playwright (E2E two-browser live update & UI tests), custom concurrency/benchmark scripts.

## 3. Architecture Overview
1. **API & Domain Layer (`backend/app/`)**:
   - `core/`: Config (env-driven, no hardcoded secrets), structured logging, security (JWT + RBAC + HMAC webhook verification), database session & transaction helpers.
   - `models/`: SQLAlchemy ORM models (`User`, `Client`, `SLAPolicy`, `Incident`, `TimelineEvent`, `Attachment`, `NotificationOutbox`, `WebhookReceipt`).
   - `schemas/`: Strict Pydantic v2 request/response schemas.
   - `services/`: Business logic (incident lifecycle, optimistic concurrency, SLA calculation & worker, outbox dispatcher, metrics MTTA/MTTR, attachment storage).
   - `api/`: Versioned REST endpoints (`/api/v1/...`), `/health`, `/health/ready`, and `/ws/incidents` WebSocket endpoint.
   - `workers/`: Background asyncio loops (with DB persistence) for SLA near-breach/breach detection and Notification Outbox delivery with exponential backoff.
2. **Frontend (`frontend/src/`)**:
   - Auth context & protected routes with RBAC-aware UI controls.
   - Live Incident Status Board with client/severity/status filters, search, and live viewer presence badges.
   - Incident Detail View: SLA countdown/status banners, optimistic-concurrency edit controls, attributed timeline, notes composer, secure attachment upload/download, and printable Post-Incident Report (`/incidents/:id/report`).
   - Metrics Dashboard: MTTA & MTTR cards, severity/client breakdown, SLA compliance rate.
   - In-app Notification Drawer & WebSocket connection status indicator with automatic reconnect.
3. **Deployment & Verification**:
   - Single-command `docker compose up --build -d` runs PostgreSQL, Mailpit, automatic Alembic migrations + idempotent demo seed, backend API + workers, and Nginx-served frontend.
   - Clean release ZIP (`IncidentNexus-v1.0.0.zip`) tested independently in an isolated directory.

## 4. Execution Phases
1. **Phase 1 — Planning & Specifications:** `MASTER_PLAN.md`, `REQUIREMENTS.md`, `TASK_TRACKER.md`, `ACCEPTANCE_MATRIX.md`.
2. **Phase 2 — Backend & Database:** Models, Alembic migrations, seed data, REST API, WebSocket hub + presence, SLA & Outbox workers.
3. **Phase 3 — Frontend:** Responsive React TypeScript UI, WebSocket client with reconnect & presence, printable report, accessible controls.
4. **Phase 4 — Docker & Tooling:** `docker-compose.yml`, Dockerfiles, Nginx config, `.env.example`, `scripts/send_webhook.py`, `scripts/demo_seed.py`.
5. **Phase 5 — Verification & Testing:** Unit, integration, security, concurrency, restart persistence, performance benchmarks, two-browser E2E live updates (<2s).
6. **Phase 6 — Documentation & Release:** `README.md`, `ARCHITECTURE.md`, `SECURITY.md`, `CHANGELOG.md`, `TEST_REPORT.md`, `BENCHMARK_REPORT.md`, `RELEASE_CHECKLIST.md`, `DEMO_SCRIPT.md`, versioned source ZIP, and clean-environment extraction test.
