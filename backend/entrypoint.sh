#!/usr/bin/env sh
set -eu

echo "[IncidentNexus] Running Alembic migrations..."
alembic upgrade head

echo "[IncidentNexus] Running idempotent demo seed..."
python -m app.seed

echo "[IncidentNexus] Starting FastAPI server..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
