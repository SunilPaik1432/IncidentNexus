# IncidentNexus

Production-quality SOC incident management platform built with **FastAPI**, **PostgreSQL**, **React TypeScript**, **WebSockets**, **Docker Compose**, and **Mailpit**.

## Prerequisites
- **Docker** & **Docker Compose** (Docker Desktop on Windows/macOS, or Docker Engine + Compose plugin on Linux)
- Optional for local scripts/tests: Python 3.11+ and Node.js 20+
- Target clean installation time: **< 15 minutes**

## Quick Install & Run (Windows / Linux / macOS)
1. Extract the release archive and enter the project directory:
   ```bash
   cd IncidentNexus
   ```
2. (Optional) Copy `.env.example` to `.env` to customize secrets or ports:
   ```bash
   cp .env.example .env
   ```
3. (Optional) Run the non-destructive port preflight check:
   ```bash
   python scripts/preflight_ports.py
   ```
   If port `8090`, `8000`, or `8025` is in use by another app, override it in `.env` (e.g., `FRONTEND_PORT=8091`).
4. Build and start all services (PostgreSQL, Mailpit, FastAPI backend with automatic Alembic migrations + demo seed, and Nginx-served React frontend):
   ```bash
   docker compose up --build -d
   ```
5. Verify services are healthy:
   ```bash
   docker compose ps
   curl http://127.0.0.1:8090/health/ready
   ```

## Documented Ports & URLs
All host bindings are scoped to `127.0.0.1`; PostgreSQL (`5432`) and SMTP (`1025`) remain internal to the Docker network.

| Service | Default URL | Env Override | Purpose |
|---|---|---|---|
| **Web UI (Frontend)** | `http://127.0.0.1:8090` | `FRONTEND_PORT` | React TypeScript SOC Console (proxied `/api` & `/ws`) |
| **Backend API** | `http://127.0.0.1:8000` | `BACKEND_PORT` | FastAPI REST & WebSocket (`/docs` for OpenAPI) |
| **Mailpit Web UI** | `http://127.0.0.1:8025` | `MAILPIT_UI_PORT` | Inspect outbound SOC assignment & SLA emails |

## Demo Accounts
| Role | Email | Password | Permissions |
|---|---|---|---|
| **Admin** | `admin@incidentnexus.dev` | `Admin123!` | Full access (users, clients, incidents, triage) |
| **SOC Lead** | `lead@incidentnexus.dev` | `Analyst123!` | Create, assign, triage, resolve, notes, attachments |
| **Analyst** | `analyst@incidentnexus.dev` | `Analyst123!` | Create, assign, triage, resolve, notes, attachments |
| **Viewer** | `viewer@incidentnexus.dev` | `Viewer123!` | Read-only Kanban/list, timeline, metrics, printable reports |

## Configure
All settings are environment-driven (see `.env.example`):
- `JWT_SECRET_KEY`: HMAC key for JWT access tokens (change in production).
- `WEBHOOK_SECRET`: Shared secret for `X-Webhook-Signature` HMAC-SHA256 verification.
- `CORS_ORIGINS`: Allowed frontend origins (defaults include `http://localhost:8090` and `http://127.0.0.1:8090`).
- `SLA_CHECK_INTERVAL_SECONDS` / `OUTBOX_POLL_INTERVAL_SECONDS`: Background worker cadences.
- `AUTO_SEED_DEMO`: Set `false` to disable automatic demo seeding on startup.

## Use
1. **Live Status Kanban & List:** View incidents across all 6 lifecycle columns (`open`, `acknowledged`, `investigating`, `mitigated`, `resolved`, `closed`), filter by client/severity/status/search, and observe live viewer presence + `<2s` WebSocket updates.
2. **Webhook Ingestion:**
   ```bash
   python scripts/send_webhook.py
   python scripts/send_webhook.py --invalid-signature
   ```
3. **Triage, Notes & Attachments:** Open any incident to update status/owner (guarded by optimistic concurrency `version`), add attributed notes, or upload validated evidence files.
4. **Notifications & Email:** Assigning an incident or triggering an SLA warning/breach creates an in-app notification and delivers an email to Mailpit (`http://127.0.0.1:8025`).
5. **Reports & Metrics:** Open **Printable Post-Incident Report** from any incident, or visit **MTTA / MTTR Metrics**.

## Troubleshoot
- **Port conflict (`8090`, `8000`, `8025`):** Run `python scripts/preflight_ports.py` and set e.g. `FRONTEND_PORT=8091` in `.env`.
- **Windows CRLF on `entrypoint.sh`:** `backend/Dockerfile` automatically strips `\r` during image build.
- **Inspect backend logs / ops metrics:** `docker compose logs -f backend` and `curl http://127.0.0.1:8090/health/metrics`

## Reproducible Test Commands
- **Backend Unit & Integration Tests with Coverage (Linux / GitHub Actions CI):**
  ```bash
  cd backend
  pip install -r requirements.txt -r requirements-test.txt
  python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=90
  ```
- **Isolated PostgreSQL 16 Integration Suite (against running Docker Compose):**
  ```bash
  docker compose exec -T backend sh -c "PYTHONPATH=/app python -" < backend/tests/pg_integration_suite.py
  ```
- **Frontend TypeCheck & Production Build:**
  ```bash
  cd frontend && npm ci && npm run build
  ```
- **Playwright Two-Browser E2E (against running Docker stack at `127.0.0.1:8090`):**
  ```powershell
  backend\.venv\Scripts\python.exe backend\tests\e2e_playwright_suite.py
  ```

*Note on installation timing:* Isolated Docker Compose startup with cached base layers completed in `108.46s`; cold uncached builds depend on `pip`/`npm` download speed (target `< 15 minutes`).

## Shutdown & Uninstall
- **Non-destructive stop (preserves database & uploaded attachments):**
  ```bash
  docker compose down
  ```
- **Destructive uninstall (removes containers AND deletes all PostgreSQL/upload volumes):**
  ```bash
  docker compose down -v
  ```
