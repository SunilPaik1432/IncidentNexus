# IncidentNexus — 5-Minute Demo Recording Script

**Target Duration:** 5:00 (300 seconds)
**Note:** This is a recording script for manual execution; recording and public link upload are performed by the presenter.

---

## [0:00 – 0:55] Clean Installation & Health Verification
- Show extracted `IncidentNexus` directory.
- Run `python scripts/preflight_ports.py` to confirm ports `8090`, `8000`, `8025` are available.
- Show the previously completed installation and `docker compose ps` (all 4 containers healthy). Report measured installation time separately; do not imply installation completed within the recording segment.
- Run `curl http://127.0.0.1:8090/health/ready` -> `{"status":"ready","database":"connected"}`.

## [0:55 – 2:00] RBAC, Status Kanban & Two-Browser Live Updates (<2s)
- Open **Browser A** (`http://127.0.0.1:8090`) and sign in as **Analyst** (`analyst@incidentnexus.dev`).
- Open **Browser B** (Incognito) and sign in as **SOC Lead** (`lead@incidentnexus.dev`).
- Highlight **2 viewing** live presence badge and the **6-column status Kanban board** (`Open`, `Acknowledged`, `Investigating`, `Mitigated`, `Resolved`, `Closed`).
- In Browser A, create a `P1` incident assigned to **Priya Nair (SOC Lead)**; show it appear in Browser B's `Open` column without refresh; demonstrate the required under-2-second synchronization.
- Demonstrate client/severity/search filters.

## [2:00 – 2:55] Authenticated Webhook & Invalid Rejection
- Run `python scripts/send_webhook.py --invalid-signature` -> show `HTTP 401`.
- Run `python scripts/send_webhook.py` -> show `HTTP 201` and instant appearance on the Kanban board.
- Re-run with the same `--idempotency-key` -> show `HTTP 200 idempotent_replay` (no duplicate).

## [2:55 – 4:00] Triage, Timeline, Attachments & Mailpit Emails
- In Browser B, open the notification bell to show the in-app assignment alert, then open **Mailpit** (`http://127.0.0.1:8025`) to display the delivered assignment & SLA emails.
- Open the incident detail view, transition status to `Investigating`, add an attributed investigation note, and upload a `.txt` evidence attachment.

## [4:00 – 5:00] Printable Report, MTTA/MTTR Metrics & Clean Shutdown
- Click **Printable Post-Incident Report** and show the `@media print` layout.
- Open **MTTA / MTTR Metrics** to show MTTA, MTTR, SLA compliance %, and severity breakdown.
- Explain `docker compose down` preserves volumes. Warn that `docker compose down -v` permanently deletes project data. Do not execute destructive cleanup during the demo.
