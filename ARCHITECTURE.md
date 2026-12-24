# IncidentNexus — Architecture (v1.1.0)

## 1. System Topology
```
[Browser A / B] --HTTP/WS--> [Nginx Frontend (:8090)]
                                 |-- /api/* --> [FastAPI Backend (:8000)]
                                 |-- /ws/*  --> [FastAPI WebSocket Hub (seq + ring buffer)]
                                                     |
                       +-----------------------------+-----------------------------+
                       |                                                           |
                       v                                                           v
              [PostgreSQL 16 (internal :5432)]                           [Mailpit (internal :1025 / :8025)]
       (Incidents, Timeline, Outbox, Receipts)                        (Email Delivery & Inspection)
```

## 2. Reliability & Hardening Design (v1.1.0)
- **WebSocket Sequenced Recovery (`ws_manager.py`, `ws.py`, `useIncidentSocket.ts`):** Every broadcast carries a monotonic `seq` and `event_id` stored in a 500-event ring buffer. Reconnecting clients pass `?since_seq=<n>` (or `sync` on heartbeat drift) to replay missed events, deduplicate `seq <= lastSeq`, or trigger a full REST resync if `resync_required` is returned.
- **Atomic SLA Engine (`sla_service.py`):** Near-breach (`>=75%` elapsed) and breach transitions execute atomic conditional SQL `UPDATE ... WHERE flag IS FALSE` statements before inserting `TimelineEvent` or `NotificationOutbox` rows, preventing duplicate notifications.
- **Atomic Outbox & Dead-Lettering (`notification_service.py`):** Workers claim due `pending` jobs atomically (`status='processing'`, `claimed_at`), reclaim stale `processing` rows after `120s`, retry with bounded exponential backoff, and transition exhausted rows (`attempts >= 5`) to `dead_letter`.
- **Indexed Queries (`002_hardening_indexes_and_outbox.py`):** Composite indexes on `(status, severity)`, `(client_id, created_at)`, `(status, created_at)`, `(owner_id, status)`, `(ack_deadline)`, `(resolve_deadline)`, and `(recipient_user_id, channel, created_at)`.
- **Observability (`logging.py`, `health.py`):** Structured JSON logs with `X-Request-ID` correlation, sensitive-key scrubbing, `/health`, `/health/ready`, and `/health/metrics`.
