# IncidentNexus — Security Posture & Controls (v1.1.0)

## 1. Authentication, RBAC & Rate Limiting
- Passwords hashed with `bcrypt` (per-password salt); stateless `HS256` JWT tokens.
- Role-Based Access Control enforced via `require_roles(...)` (`admin`, `analyst`, `viewer`).
- In-process sliding-window rate limiter (`rate_limit.py`) protects `POST /api/v1/auth/login` (`RATE_LIMIT_LOGIN_PER_MIN`) and `POST /api/v1/webhooks/incidents` (`RATE_LIMIT_WEBHOOK_PER_MIN`), returning `429 Too Many Requests` with `Retry-After`.

## 2. Webhook Authentication, Size Limits & Idempotency
- `POST /api/v1/webhooks/incidents` enforces `MAX_WEBHOOK_BYTES` (`256 KB`, returning `413` if exceeded).
- Verifies `X-Webhook-Timestamp` (`±300s` replay window) and `X-Webhook-Signature` (`sha256=<hex>` via `hmac.compare_digest`).
- `WebhookReceipt` unique `idempotency_key` guarantees exactly-once creation even under concurrent identical requests.

## 3. Attachment & Logging Hygiene
- Strict extension/MIME allowlist, `10 MB` limit, `sanitize_filename`, UUID disk storage, `X-Content-Type-Options: nosniff`, and `Content-Disposition: attachment`.
- `redact_sensitive_processor` in `logging.py` scrubs `password`, `token`, `access_token`, `authorization`, `secret`, `x-webhook-signature` from all JSON logs.
