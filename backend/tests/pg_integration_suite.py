"""Isolated PostgreSQL integration & reliability suite (runs against temporary incidentnexus_test DB)."""

import asyncio
import json
import os
import subprocess
import time
from datetime import datetime, timedelta, timezone

import asyncpg
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

# Point to isolated PostgreSQL test database
PG_HOST = os.getenv("PG_HOST", "postgres")
PG_USER = os.getenv("POSTGRES_USER", "incidentnexus")
PG_PASS = os.getenv("POSTGRES_PASSWORD", "incidentnexus")
TEST_DB = "incidentnexus_test"

os.environ["DATABASE_URL"] = f"postgresql+asyncpg://{PG_USER}:{PG_PASS}@{PG_HOST}:5432/{TEST_DB}"
os.environ["DATABASE_SYNC_URL"] = f"postgresql+psycopg2://{PG_USER}:{PG_PASS}@{PG_HOST}:5432/{TEST_DB}"
os.environ["ENABLE_WORKERS"] = "false"
os.environ["AUTO_SEED_DEMO"] = "false"
os.environ["UPLOAD_DIR"] = "/tmp/incidentnexus_pg_test_uploads"
os.environ["JWT_SECRET_KEY"] = "pg-test-jwt-secret-key-32-chars-min"
os.environ["WEBHOOK_SECRET"] = "pg-test-webhook-secret"

from app.core.config import get_settings
from app.core.database import get_session_factory, reset_db_engine
from app.core.security import compute_webhook_signature
from app.main import create_app
from app.models.entities import Client, Incident, NotificationOutbox, User
from app.seed import seed_demo_data
from app.services.notification_service import enqueue_notification, process_outbox_batch
from app.services.sla_service import evaluate_sla_states


async def setup_isolated_db() -> None:
    conn = await asyncpg.connect(host=PG_HOST, user=PG_USER, password=PG_PASS, database="postgres")
    try:
        await conn.execute(f"DROP DATABASE IF EXISTS {TEST_DB}")
        await conn.execute(f"CREATE DATABASE {TEST_DB}")
    finally:
        await conn.close()

    subprocess.run(["alembic", "upgrade", "head"], check=True)
    get_settings.cache_clear()
    reset_db_engine()
    factory = get_session_factory()
    async with factory() as db:
        await seed_demo_data(db)


async def teardown_isolated_db() -> None:
    engine = get_session_factory()
    _ = engine
    from app.core.database import get_engine
    await get_engine().dispose()
    reset_db_engine()
    conn = await asyncpg.connect(host=PG_HOST, user=PG_USER, password=PG_PASS, database="postgres")
    try:
        await conn.execute(
            f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{TEST_DB}' AND pid <> pg_backend_pid()"
        )
        await conn.execute(f"DROP DATABASE IF EXISTS {TEST_DB}")
    finally:
        await conn.close()


async def run_tests() -> None:
    await setup_isolated_db()
    app = create_app()
    transport = ASGITransport(app=app)
    results = []

    try:
        async with AsyncClient(transport=transport, base_url="http://pgtest") as client:
            # 1. Auth & RBAC
            r_analyst = await client.post(
                "/api/v1/auth/login",
                json={"email": "analyst@incidentnexus.dev", "password": "Analyst123!"},
            )
            assert r_analyst.status_code == 200
            analyst_token = r_analyst.json()["access_token"]
            headers = {"Authorization": f"Bearer {analyst_token}"}

            r_viewer = await client.post(
                "/api/v1/auth/login",
                json={"email": "viewer@incidentnexus.dev", "password": "Viewer123!"},
            )
            viewer_headers = {"Authorization": f"Bearer {r_viewer.json()['access_token']}"}

            clients = (await client.get("/api/v1/clients", headers=headers)).json()
            client_id = clients[0]["id"]

            r_unauth = await client.post("/api/v1/incidents", json={"title": "X", "client_id": client_id, "severity": "P3"})
            assert r_unauth.status_code == 401
            r_forbidden = await client.post(
                "/api/v1/incidents",
                headers=viewer_headers,
                json={"title": "Blocked", "client_id": client_id, "severity": "P3", "affected_systems": []},
            )
            assert r_forbidden.status_code == 403
            results.append("PG-01 Auth & RBAC: PASS")

            # 2. True Concurrent Optimistic Locking on PostgreSQL
            c_resp = await client.post(
                "/api/v1/incidents",
                headers=headers,
                json={"title": "PG Concurrency Test", "client_id": client_id, "severity": "P2", "affected_systems": ["pg-01"]},
            )
            assert c_resp.status_code == 201
            inc_id = c_resp.json()["id"]

            p1, p2 = await asyncio.gather(
                client.patch(f"/api/v1/incidents/{inc_id}", headers=headers, json={"version": 1, "status": "acknowledged"}),
                client.patch(f"/api/v1/incidents/{inc_id}", headers=headers, json={"version": 1, "status": "investigating"}),
            )
            assert sorted([p1.status_code, p2.status_code]) == [200, 409], f"Got {[p1.status_code, p2.status_code]}"
            results.append("PG-02 Concurrent Optimistic Locking (200 + 409): PASS")

            # 3. True Concurrent Webhook Idempotency + Invalid Signature
            wh_body = json.dumps({
                "external_id": "pg-wh-idem-01",
                "title": "PG Concurrent Webhook Alert",
                "description": "Concurrent webhook test",
                "client_slug": "fincore",
                "severity": "P1",
                "owner_email": "analyst@incidentnexus.dev",
                "affected_systems": ["fw-01"],
            }).encode("utf-8")
            ts = str(int(time.time()))
            sig = compute_webhook_signature("pg-test-webhook-secret", ts, wh_body)

            r_bad = await client.post(
                "/api/v1/webhooks/incidents",
                content=wh_body,
                headers={"Content-Type": "application/json", "X-Webhook-Timestamp": ts, "X-Webhook-Signature": "sha256=bad", "Idempotency-Key": "pg-wh-idem-01"},
            )
            assert r_bad.status_code == 401

            w1, w2 = await asyncio.gather(
                client.post(
                    "/api/v1/webhooks/incidents",
                    content=wh_body,
                    headers={"Content-Type": "application/json", "X-Webhook-Timestamp": ts, "X-Webhook-Signature": sig, "Idempotency-Key": "pg-wh-idem-01"},
                ),
                client.post(
                    "/api/v1/webhooks/incidents",
                    content=wh_body,
                    headers={"Content-Type": "application/json", "X-Webhook-Timestamp": ts, "X-Webhook-Signature": sig, "Idempotency-Key": "pg-wh-idem-01"},
                ),
            )
            assert sorted([w1.status_code, w2.status_code]) == [200, 201], f"Got {[w1.status_code, w2.status_code]}"
            assert w1.json()["incident"]["id"] == w2.json()["incident"]["id"]
            results.append("PG-03 Concurrent Webhook Idempotency & Signature Rejection: PASS")

            # 4. Attachment Validation
            r_bad_att = await client.post(
                f"/api/v1/incidents/{inc_id}/attachments",
                headers=headers,
                files={"file": ("evil.sh", b"echo hi", "text/plain")},
            )
            assert r_bad_att.status_code == 400
            r_good_att = await client.post(
                f"/api/v1/incidents/{inc_id}/attachments",
                headers=headers,
                files={"file": ("../evidence.log", b"2026-12-24 alert", "text/plain")},
            )
            assert r_good_att.status_code == 201
            results.append("PG-04 Attachment Validation & Sanitization: PASS")

        # 5. SLA Boundary, Warning/Breach Persistence & Restart Recovery
        factory = get_session_factory()
        now = datetime.now(timezone.utc)
        async with factory() as db:
            fincore = (await db.execute(select(Client).where(Client.slug == "fincore"))).scalar_one()
            sla_inc = Incident(
                incident_key="INC-PG-SLA",
                title="PG SLA Boundary Test",
                description="Testing SLA boundaries",
                client_id=fincore.id,
                severity="P1",
                status="open",
                source="manual",
                affected_systems=["pg-core"],
                version=1,
                created_at=now - timedelta(minutes=12),
                updated_at=now - timedelta(minutes=12),
                ack_deadline=now + timedelta(minutes=3),
                resolve_deadline=now + timedelta(minutes=228),
            )
            db.add(sla_inc)
            await db.commit()
            sla_id = sla_inc.id
            await evaluate_sla_states(db)

        reset_db_engine()
        factory2 = get_session_factory()
        async with factory2() as db2:
            reloaded = (await db2.execute(select(Incident).where(Incident.id == sla_id))).scalar_one()
            assert reloaded.sla_ack_warned is True
            assert reloaded.sla_ack_breached is False
            reloaded.ack_deadline = datetime.now(timezone.utc) - timedelta(seconds=10)
            await db2.commit()
            await evaluate_sla_states(db2)
            reloaded2 = (await db2.execute(select(Incident).where(Incident.id == sla_id))).scalar_one()
            assert reloaded2.sla_ack_breached is True
        results.append("PG-05 SLA Boundaries & Restart Recovery: PASS")

        # 6. Notification Outbox Retry Behavior
        os.environ["SMTP_HOST"] = "nonexistent-smtp-host.invalid"
        get_settings.cache_clear()
        async with factory2() as db3:
            user = (await db3.execute(select(User).where(User.email == "analyst@incidentnexus.dev"))).scalar_one()
            _, email_row = enqueue_notification(
                db3,
                incident_id=sla_id,
                recipient=user,
                event_type="assignment",
                subject="Retry Test",
                body="Testing retry backoff",
            )
            await db3.commit()
            email_id = email_row.id
            await process_outbox_batch(db3)
            row_after = (await db3.execute(select(NotificationOutbox).where(NotificationOutbox.id == email_id))).scalar_one()
            assert row_after.attempts == 1
            assert row_after.status == "pending"
            assert row_after.last_error is not None
            assert row_after.next_retry_at > datetime.now(timezone.utc)
        results.append("PG-06 Outbox Retry & Exponential Backoff: PASS")

        print("\n".join(results))
        print(f"ALL {len(results)} POSTGRESQL INTEGRATION TESTS PASSED")
    finally:
        await teardown_isolated_db()


if __name__ == "__main__":
    asyncio.run(run_tests())
