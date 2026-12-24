# IncidentNexus — Release Checklist

- [x] `MASTER_PLAN.md`, `REQUIREMENTS.md`, `TASK_TRACKER.md`, `ACCEPTANCE_MATRIX.md` complete
- [x] Pinned backend (`backend/requirements.txt`) & frontend (`frontend/package.json` + `package-lock.json`)
- [x] `.dockerignore` files added for `backend/` and `frontend/`
- [x] Configurable port `8090` consistent across `docker-compose.yml`, `.env.example`, `README.md`, `scripts/`, and CORS
- [x] Alembic migration (`001_initial_schema.py`) and idempotent demo seed (`app/seed.py`)
- [x] Unit (`pytest` 10/10), PostgreSQL integration (6/6), Playwright two-browser E2E (10/10), Mailpit email, and bounded performance tests recorded in `TEST_REPORT.md` and `BENCHMARK_REPORT.md`
- [x] Fresh versioned source ZIP (`IncidentNexus-v1.0.0.zip`, `119,087` bytes) created and independently verified in isolated Compose project (`incidentnexus_verify`, `89.01s` cached build)
- [x] Exact 5-minute demo script (`DEMO_SCRIPT.md`) prepared
