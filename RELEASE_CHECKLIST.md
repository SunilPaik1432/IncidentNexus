# IncidentNexus — Release Checklist (v1.1.0)

- [x] Separate Git hardening branch (`hardening/v1.1.0`) created without modifying `main` or v1.0.0 volumes
- [x] WebSocket event sequencing (`seq`), ring buffer, and `?since_seq=` / `sync` reconnect recovery
- [x] Atomic SLA warning/breach claiming & atomic outbox job claiming with `dead_letter` handling
- [x] Rate limiting (`429`), webhook payload limit (`413`), sensitive-key log redaction, and `/health/metrics`
- [x] Alembic migration `002_hardening_indexes_and_outbox.py` applied cleanly
- [x] GitHub Actions CI workflow (`.github/workflows/ci.yml`) added
- [x] 62 automated tests passed across suites (46 pytest @ 95.29% GitHub Linux CI coverage, 6 PostgreSQL integration, 10 Playwright E2E) + 200-client stress benchmark
- [x] Pre-release archive verified in isolated Compose project (`incidentnexus_v110_verify`, `108.46s` with cached layers). Final published archive requires separate verification.

- [x] GitHub Actions run 51509739655: all 3 jobs passed.
- [ ] Final published ZIP download and isolated installation verification.
- [ ] Public demo video accessibility verification.
