# IncidentNexus — Architecture

## 1. System Topology
```
[Browser A / B] --HTTP/WS--> [Nginx Frontend (:8080)]
                                 |-- /api/* --> [FastAPI Backend (:8000)]
                                 |-- /ws/*  --> [FastAPI WebSocket Hub]
                                                     |
                       +-----------------------------+-----------------------------+
                       |                                                           |
                       v                                                           v
              [PostgreSQL 16 (:5432)]                                     [Mailpit (:1025 / :8025)]
       (Incidents, Timeline, Outbox, Receipts)                        (Email Delivery & Inspection)
```

## 2. Backend Modular Design (`backend/app/`)
- **`core/`**: Environment-driven `Settings`, `structlog` JSON logging with `X-Request-ID`, async SQLAlchemy 2.0 engine, `bcrypt` + PyJWT + HMAC-SHA256 helpers.
- **`models/entities.py`**: Relational schema (`User`, `Client`, `SLAPolicy`, `Incident`, `TimelineEvent`, `Attachment`, `NotificationOutbox`, `WebhookReceipt`).
- **`services/`**:
  - `incident_service.py`: Transactional incident creation/updates, optimistic concurrency (`version` check -> `409 Conflict`), webhook idempotency (`WebhookReceipt`), and attributed timeline writes.
  - `sla_service.py`: Persistent SLA deadlines (`ack_deadline`, `resolve_deadline`), near-breach (`>=75%` elapsed) and breach flags evaluated by background worker.
  - `notification_service.py`: Transactional outbox (`in_app` + `email`) with exponential backoff retries.
  - `attachment_service.py`: Extension/MIME allowlist, size limit (10 MB), SHA-256 checksum, UUID disk storage.
  - `metrics_service.py`: MTTA, MTTR, SLA compliance %, and severity breakdown.
  - `ws_manager.py`: Room-aware WebSocket hub (`board`, `incident:<id>`) tracking live viewer presence.
- **`workers/runner.py`**: Asyncio background loops for SLA evaluation and outbox delivery, safely surviving container restarts because all state is persisted in PostgreSQL.

## 3. Frontend Design (`frontend/src/`)
- **Auth & RBAC (`context/AuthContext.tsx`)**: Persists JWT, exposes `canEdit` / `isAdmin` flags.
- **Resilient WebSocket (`hooks/useIncidentSocket.ts`)**: Exponential backoff reconnect (`1s` to `15s`), 25s heartbeat ping, room switching, and automatic state resync on reconnect.
- **Views**: `BoardPage`, `IncidentDetailPage`, `ReportPage` (`@media print` layout), `MetricsPage`.
