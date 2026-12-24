# IncidentNexus — Security Posture & Controls

## 1. Authentication & Authorization (RBAC)
- Passwords hashed using `bcrypt` with per-password random salt.
- Stateless JWT (`HS256`) access tokens with configurable expiration (`JWT_EXPIRE_MINUTES`).
- Role-Based Access Control enforced on every protected FastAPI route via `require_roles(...)`:
  - `admin`: User/client provisioning + full incident operations.
  - `analyst`: Create/update incidents, notes, attachments, triage.
  - `viewer`: Read-only access (`POST`/`PATCH` return `403 Forbidden`).

## 2. Webhook Authentication & Idempotency
- Incoming webhooks at `POST /api/v1/webhooks/incidents` require:
  - `X-Webhook-Timestamp`: Unix epoch seconds within `±300s` (`WEBHOOK_MAX_SKEW_SECONDS`) to prevent replay attacks.
  - `X-Webhook-Signature`: `sha256=<hex>` HMAC-SHA256 over `<timestamp>.<raw_body>` verified via constant-time `hmac.compare_digest`.
  - `Idempotency-Key` (or `external_id`): Persisted in `webhook_receipts` with a unique index to guarantee exactly-once incident creation.

## 3. Attachment Security
- Strict extension allowlist (`.txt`, `.log`, `.json`, `.csv`, `.png`, `.jpg`, `.jpeg`, `.pdf`, `.md`) and MIME allowlist.
- Maximum file size enforced (`10 MB`).
- Filenames sanitized (`sanitize_filename`) and stored under UUID-generated filenames inside `UPLOAD_DIR` with resolved-path containment checks to prevent path traversal.
- Downloads require authentication and set `X-Content-Type-Options: nosniff` and `Content-Disposition: attachment`.

## 4. Secrets & Transport Hygiene
- No hardcoded production secrets in source; `.env.example` provides development placeholders only.
- CORS origins explicitly configured via `CORS_ORIGINS`.
- Optimistic concurrency (`version`) prevents silent lost updates across concurrent analysts.
