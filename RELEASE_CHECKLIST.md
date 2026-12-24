# IncidentNexus — Release Checklist (v1.1.0)

- [x] Separate Git hardening branch (`hardening/v1.1.0`) created without modifying `main` or v1.0.0 volumes
- [x] WebSocket event sequencing (`seq`), ring buffer, and `?since_seq=` / `sync` reconnect recovery
- [x] Atomic SLA warning/breach claiming & atomic outbox job claiming with `dead_letter` handling
- [x] Rate limiting (`429`), webhook payload limit (`413`), sensitive-key log redaction, and `/health/metrics`
- [x] Alembic migration `002_hardening_indexes_and_outbox.py` applied cleanly
- [x] GitHub Actions CI workflow (`.github/workflows/ci.yml`) added
- [x] 60 automated tests passed (44 pytest @ 94% coverage, 6 PostgreSQL integration, 10 Playwright E2E) + 200-client stress benchmark
- [x] `IncidentNexus-v1.1.0.zip` (`133,269` bytes) created and independently verified in isolated Compose project (`incidentnexus_v110_verify`, `108.46s` cached)
