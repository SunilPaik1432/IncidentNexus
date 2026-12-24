import json
import time
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from starlette.testclient import TestClient

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.logging import redact_sensitive_processor
from app.core.rate_limit import rate_limiter
from app.core.security import compute_webhook_signature, create_access_token
from app.models.entities import Client, Incident, NotificationOutbox, User
from app.services.notification_service import (
    enqueue_notification,
    process_outbox_batch,
    reclaim_stale_processing,
)
from app.services.sla_service import ensure_utc, evaluate_sla_states
from app.services.ws_manager import WebSocketManager
from tests.conftest import get_token


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    rate_limiter.reset()
    yield
    rate_limiter.reset()


# --- 1. Auth, JWT, RBAC & Log Redaction ---

@pytest.mark.asyncio
async def test_login_invalid_credentials_and_inactive_user(client: AsyncClient):
    r1 = await client.post("/api/v1/auth/login", json={"email": "analyst@incidentnexus.dev", "password": "WrongPassword!"})
    assert r1.status_code == 401

    r2 = await client.post("/api/v1/auth/login", json={"email": "nobody@incidentnexus.dev", "password": "Analyst123!"})
    assert r2.status_code == 401

    factory = get_session_factory()
    async with factory() as db:
        u = (await db.execute(select(User).where(User.email == "viewer@incidentnexus.dev"))).scalar_one()
        u.is_active = False
        await db.commit()

    r3 = await client.post("/api/v1/auth/login", json={"email": "viewer@incidentnexus.dev", "password": "Viewer123!"})
    assert r3.status_code == 401


@pytest.mark.asyncio
async def test_jwt_validation_edge_cases(client: AsyncClient):
    expired = create_access_token("u-1", "analyst", "a@incidentnexus.dev", "A", expires_delta=timedelta(minutes=-5))
    r1 = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert r1.status_code == 401

    r2 = await client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not.a.valid.jwt"})
    assert r2.status_code == 401

    no_user = create_access_token("nonexistent-id", "analyst", "a@incidentnexus.dev", "A")
    r3 = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {no_user}"})
    assert r3.status_code == 401


@pytest.mark.asyncio
async def test_admin_user_and_client_conflicts_and_rbac(client: AsyncClient):
    admin_token = await get_token(client, "admin@incidentnexus.dev", "Admin123!")
    viewer_token = await get_token(client, "viewer@incidentnexus.dev", "Viewer123!")

    # Duplicate user email -> 409
    r_dup_u = await client.post(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"email": "analyst@incidentnexus.dev", "full_name": "Dup", "password": "Password123!", "role": "analyst"},
    )
    assert r_dup_u.status_code == 409

    # Viewer cannot create client -> 403
    r_v_cli = await client.post(
        "/api/v1/clients",
        headers={"Authorization": f"Bearer {viewer_token}"},
        json={"name": "Blocked Corp", "slug": "blocked-corp", "contact_email": "soc@blocked.dev", "tier": "standard"},
    )
    assert r_v_cli.status_code == 403

    # Admin creates client -> 201, duplicate -> 409
    r_cli = await client.post(
        "/api/v1/clients",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": "Apex Cyber", "slug": "apex-cyber", "contact_email": "soc@apex.dev", "tier": "enterprise"},
    )
    assert r_cli.status_code == 201
    r_dup_c = await client.post(
        "/api/v1/clients",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": "Apex Cyber", "slug": "apex-cyber", "contact_email": "soc@apex.dev", "tier": "enterprise"},
    )
    assert r_dup_c.status_code == 409


def test_log_redaction_scrubs_sensitive_keys():
    event = {
        "event": "auth_attempt",
        "password": "my-secret-password",
        "token": "eyJhbGciOiJIUzI1NiJ9",
        "x-webhook-signature": "sha256=abc",
        "request_id": "req-123",
    }
    cleaned = redact_sensitive_processor(None, "info", event)
    assert cleaned["password"] == "[REDACTED]"
    assert cleaned["token"] == "[REDACTED]"
    assert cleaned["x-webhook-signature"] == "[REDACTED]"
    assert cleaned["request_id"] == "req-123"


# --- 2. Rate Limiting ---

@pytest.mark.asyncio
async def test_login_and_webhook_rate_limiting(client: AsyncClient, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_LOGIN_PER_MIN", "3")
    monkeypatch.setenv("RATE_LIMIT_WEBHOOK_PER_MIN", "2")
    get_settings.cache_clear()

    try:
        for _ in range(3):
            r = await client.post("/api/v1/auth/login", json={"email": "analyst@incidentnexus.dev", "password": "wrong"})
            assert r.status_code == 401
        r_429 = await client.post("/api/v1/auth/login", json={"email": "analyst@incidentnexus.dev", "password": "wrong"})
        assert r_429.status_code == 429
        assert "Retry-After" in r_429.headers

        for _ in range(2):
            rw = await client.post("/api/v1/webhooks/incidents", content=b"{}")
            assert rw.status_code == 401
        rw_429 = await client.post("/api/v1/webhooks/incidents", content=b"{}")
        assert rw_429.status_code == 429
    finally:
        monkeypatch.delenv("RATE_LIMIT_LOGIN_PER_MIN", raising=False)
        monkeypatch.delenv("RATE_LIMIT_WEBHOOK_PER_MIN", raising=False)
        get_settings.cache_clear()


# --- 3. Webhook Validation & Size Limits ---

@pytest.mark.asyncio
@pytest.mark.parametrize(
    "headers,body,expected_status",
    [
        ({}, b"{}", 401),
        ({"X-Webhook-Timestamp": "not-an-int", "X-Webhook-Signature": "sha256=00"}, b"{}", 401),
        ({"X-Webhook-Timestamp": str(int(time.time()) - 999), "X-Webhook-Signature": "sha256=00"}, b"{}", 401),
    ],
)
async def test_webhook_header_rejections(client: AsyncClient, headers, body, expected_status):
    r = await client.post("/api/v1/webhooks/incidents", content=body, headers=headers)
    assert r.status_code == expected_status


@pytest.mark.asyncio
async def test_webhook_payload_size_limit_413_and_bad_json_422(client: AsyncClient, monkeypatch):
    monkeypatch.setenv("MAX_WEBHOOK_BYTES", "128")
    get_settings.cache_clear()
    try:
        big_body = b"x" * 200
        ts = str(int(time.time()))
        sig = compute_webhook_signature("test-webhook-secret", ts, big_body)
        r_big = await client.post(
            "/api/v1/webhooks/incidents",
            content=big_body,
            headers={"X-Webhook-Timestamp": ts, "X-Webhook-Signature": sig},
        )
        assert r_big.status_code == 413
    finally:
        monkeypatch.delenv("MAX_WEBHOOK_BYTES", raising=False)
        get_settings.cache_clear()

    bad_json = b'{"title": "ab"}'
    ts = str(int(time.time()))
    sig = compute_webhook_signature("test-webhook-secret", ts, bad_json)
    r_422 = await client.post(
        "/api/v1/webhooks/incidents",
        content=bad_json,
        headers={"X-Webhook-Timestamp": ts, "X-Webhook-Signature": sig},
    )
    assert r_422.status_code == 422


@pytest.mark.asyncio
async def test_webhook_unknown_client_and_owner(client: AsyncClient):
    ts = str(int(time.time()))
    body1 = json.dumps({"title": "Valid Title", "client_slug": "missing-client", "severity": "P2"}).encode()
    r1 = await client.post(
        "/api/v1/webhooks/incidents",
        content=body1,
        headers={"X-Webhook-Timestamp": ts, "X-Webhook-Signature": compute_webhook_signature("test-webhook-secret", ts, body1)},
    )
    assert r1.status_code == 400

    body2 = json.dumps({"title": "Valid Title", "client_slug": "fincore", "severity": "P2", "owner_email": "missing@dev.io"}).encode()
    r2 = await client.post(
        "/api/v1/webhooks/incidents",
        content=body2,
        headers={"X-Webhook-Timestamp": ts, "X-Webhook-Signature": compute_webhook_signature("test-webhook-secret", ts, body2)},
    )
    assert r2.status_code == 400


# --- 4. Incident Filters, Lifecycle, Notes & Attachments ---

@pytest.mark.asyncio
@pytest.mark.parametrize(
    "query_param",
    [
        "severity=P1",
        "status=resolved",
        "q=Kerberoasting",
    ],
)
async def test_incident_list_filters(client: AsyncClient, query_param):
    token = await get_token(client, "viewer@incidentnexus.dev", "Viewer123!")
    r = await client.get(f"/api/v1/incidents?{query_param}", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert len(r.json()) >= 1


@pytest.mark.asyncio
async def test_incident_crud_errors_and_lifecycle_transitions(client: AsyncClient):
    token = await get_token(client, "analyst@incidentnexus.dev", "Analyst123!")
    headers = {"Authorization": f"Bearer {token}"}

    # 404 on missing incident
    assert (await client.get("/api/v1/incidents/nonexistent-id", headers=headers)).status_code == 404
    assert (await client.patch("/api/v1/incidents/nonexistent-id", headers=headers, json={"version": 1, "status": "closed"})).status_code == 404
    assert (await client.post("/api/v1/incidents/nonexistent-id/notes", headers=headers, json={"message": "hi"})).status_code == 404

    # 400 on invalid client / owner
    assert (
        await client.post("/api/v1/incidents", headers=headers, json={"title": "Bad Client", "client_id": "bad", "severity": "P3"})
    ).status_code == 400

    clients = (await client.get("/api/v1/clients", headers=headers)).json()
    users = (await client.get("/api/v1/users", headers=headers)).json()
    lead = next(u for u in users if u["email"] == "lead@incidentnexus.dev")

    r_create = await client.post(
        "/api/v1/incidents",
        headers=headers,
        json={
            "title": "Lifecycle Full Test",
            "description": "Initial desc",
            "client_id": clients[0]["id"],
            "severity": "P3",
            "owner_id": lead["id"],
            "affected_systems": ["srv-1"],
        },
    )
    assert r_create.status_code == 201
    inc = r_create.json()

    # Patch title, description, severity, systems, summary, unassign, and resolve -> close
    r_upd = await client.patch(
        f"/api/v1/incidents/{inc['id']}",
        headers=headers,
        json={
            "version": 1,
            "title": "Lifecycle Full Test Updated",
            "description": "Updated desc",
            "severity": "P1",
            "affected_systems": ["srv-1", "srv-2"],
            "resolution_summary": "Mitigated via firewall rule",
            "unassign_owner": True,
            "status": "resolved",
        },
    )
    assert r_upd.status_code == 200
    body = r_upd.json()
    assert body["version"] == 2
    assert body["acknowledged_at"] is not None
    assert body["resolved_at"] is not None
    assert body["owner_id"] is None

    r_close = await client.patch(
        f"/api/v1/incidents/{inc['id']}",
        headers=headers,
        json={"version": 2, "status": "closed"},
    )
    assert r_close.status_code == 200
    assert r_close.json()["closed_at"] is not None

    # Add note
    r_note = await client.post(
        f"/api/v1/incidents/{inc['id']}/notes",
        headers=headers,
        json={"message": "Post-mortem completed."},
    )
    assert r_note.status_code == 201
    assert r_note.json()["event_type"] == "note_added"


@pytest.mark.asyncio
async def test_attachment_validation_edge_cases(client: AsyncClient):
    token = await get_token(client, "analyst@incidentnexus.dev", "Analyst123!")
    headers = {"Authorization": f"Bearer {token}"}
    incidents = (await client.get("/api/v1/incidents", headers=headers)).json()
    inc_id = incidents[0]["id"]

    # Empty file -> 400
    r_empty = await client.post(
        f"/api/v1/incidents/{inc_id}/attachments",
        headers=headers,
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert r_empty.status_code == 400

    # Unsupported content type -> 400
    r_mime = await client.post(
        f"/api/v1/incidents/{inc_id}/attachments",
        headers=headers,
        files={"file": ("script.txt", b"alert(1)", "application/x-msdownload")},
    )
    assert r_mime.status_code == 400

    # Missing attachment download -> 404
    r_404 = await client.get(f"/api/v1/incidents/{inc_id}/attachments/missing-att/download", headers=headers)
    assert r_404.status_code == 404


# --- 5. SLA Engine Boundary & Duplicate Prevention ---

@pytest.mark.asyncio
async def test_sla_boundaries_and_no_duplicate_notifications(app_instance):
    factory = get_session_factory()
    now = datetime.now(timezone.utc)

    # Naive UTC normalization check
    naive = datetime(2026, 12, 24, 12, 0, 0)
    assert ensure_utc(naive).tzinfo == timezone.utc
    assert ensure_utc(None) is None

    async with factory() as db:
        fincore = (await db.execute(select(Client).where(Client.slug == "fincore"))).scalar_one()
        # Below 75% (10m of 15m = 66.7%) -> no warning
        inc_below = Incident(
            incident_key="INC-SLA-BELOW",
            title="Below 75%",
            description="",
            client_id=fincore.id,
            severity="P1",
            status="open",
            source="manual",
            affected_systems=[],
            version=1,
            created_at=now - timedelta(minutes=10),
            updated_at=now - timedelta(minutes=10),
            ack_deadline=now + timedelta(minutes=5),
            resolve_deadline=now + timedelta(minutes=230),
        )
        # Exactly at 75% (11.25m -> 12m of 15m) -> warning
        inc_warn = Incident(
            incident_key="INC-SLA-WARN",
            title="At 80%",
            description="",
            client_id=fincore.id,
            severity="P1",
            status="open",
            source="manual",
            affected_systems=[],
            version=1,
            created_at=now - timedelta(minutes=12),
            updated_at=now - timedelta(minutes=12),
            ack_deadline=now + timedelta(minutes=3),
            resolve_deadline=now + timedelta(minutes=228),
        )
        db.add_all([inc_below, inc_warn])
        await db.commit()

        await evaluate_sla_states(db)
        await evaluate_sla_states(db)  # Second pass must NOT duplicate notifications

        b_row = (await db.execute(select(Incident).where(Incident.id == inc_below.id))).scalar_one()
        w_row = (await db.execute(select(Incident).where(Incident.id == inc_warn.id))).scalar_one()
        assert b_row.sla_ack_warned is False
        assert w_row.sla_ack_warned is True

        notifs = (
            await db.execute(
                select(NotificationOutbox).where(
                    NotificationOutbox.incident_id == inc_warn.id,
                    NotificationOutbox.event_type == "sla_near_breach",
                )
            )
        ).scalars().all()
        assert len(notifs) == 2  # 1 in_app + 1 email, never duplicated


# --- 6. Outbox Atomic Claiming, Dead-Letter & Notifications API ---

@pytest.mark.asyncio
async def test_outbox_dead_letter_reclaim_and_notifications_api(client: AsyncClient):
    factory = get_session_factory()
    async with factory() as db:
        user = (await db.execute(select(User).where(User.email == "analyst@incidentnexus.dev"))).scalar_one()
        in_app, email_row = enqueue_notification(
            db,
            incident_id=None,
            recipient=user,
            event_type="assignment",
            subject="Dead Letter Test",
            body="Testing retry exhaustion",
        )
        # Set attempts to max - 1 so next failure dead-letters it
        email_row.attempts = get_settings().OUTBOX_MAX_ATTEMPTS - 1
        await db.commit()
        email_id = email_row.id
        in_app_id = in_app.id

        with patch("app.services.notification_service.send_smtp_email", new=AsyncMock(side_effect=RuntimeError("SMTP down"))):
            await process_outbox_batch(db)

        reloaded_email = (
            await db.execute(select(NotificationOutbox).where(NotificationOutbox.id == email_id).execution_options(populate_existing=True))
        ).scalar_one()
        assert reloaded_email.status == "dead_letter"
        assert "SMTP down" in (reloaded_email.last_error or "")

        # Stale processing reclaim test
        reloaded_email.status = "processing"
        reloaded_email.claimed_at = datetime.now(timezone.utc) - timedelta(seconds=300)
        await db.commit()
        reclaimed = await reclaim_stale_processing(db, stale_seconds=120)
        assert reclaimed == 1

    # Notifications REST API & Operational Metrics
    token = await get_token(client, "analyst@incidentnexus.dev", "Analyst123!")
    headers = {"Authorization": f"Bearer {token}"}
    r_list = await client.get("/api/v1/notifications", headers=headers)
    assert r_list.status_code == 200
    assert any(n["id"] == in_app_id for n in r_list.json())

    r_read = await client.post(f"/api/v1/notifications/{in_app_id}/read", headers=headers)
    assert r_read.status_code == 200
    assert r_read.json()["is_read"] is True

    r_404 = await client.post("/api/v1/notifications/nonexistent/read", headers=headers)
    assert r_404.status_code == 404

    r_ops = await client.get("/health/metrics")
    assert r_ops.status_code == 200
    assert "outbox" in r_ops.json()
    assert "ws_event_seq" in r_ops.json()


# --- 7. WebSocket Event Sequencing, Recovery & Failure Injection ---

@pytest.mark.asyncio
async def test_ws_manager_sequence_and_ring_buffer_recovery():
    mgr = WebSocketManager(max_event_history=3)
    await mgr.broadcast_all({"type": "incident.created", "incident_id": "1"})
    await mgr.broadcast_all({"type": "incident.updated", "incident_id": "1"})
    await mgr.broadcast_all({"type": "incident.updated", "incident_id": "2"})
    assert mgr.current_seq == 3

    missed, resync, curr = mgr.get_events_since(1)
    assert resync is False
    assert curr == 3
    assert [e["seq"] for e in missed] == [2, 3]

    # Overflow beyond max_event_history=3
    await mgr.broadcast_all({"type": "incident.updated", "incident_id": "3"})
    missed2, resync2, curr2 = mgr.get_events_since(0)
    assert resync2 is True
    assert curr2 == 4
    assert missed2 == []


def test_ws_sync_ping_and_invalid_token(app_instance):
    with TestClient(app_instance) as sync_client:
        # Invalid token closes with 4001
        with pytest.raises(Exception):
            with sync_client.websocket_connect("/ws/incidents?token=invalid"):
                pass

        token = sync_client.post(
            "/api/v1/auth/login",
            json={"email": "analyst@incidentnexus.dev", "password": "Analyst123!"},
        ).json()["access_token"]

        with sync_client.websocket_connect(f"/ws/incidents?token={token}&room=board&since_seq=0") as ws:
            _ = ws.receive_json()  # presence.update
            sync_msg = ws.receive_json()
            assert sync_msg["type"] == "sync.response"

            ws.send_json({"type": "ping"})
            pong = ws.receive_json()
            assert pong["type"] == "pong"

            ws.send_json({"type": "presence.room", "room": "incident:test-1"})
            room_pres = ws.receive_json()
            assert room_pres["type"] == "presence.update"
            assert room_pres["room"] == "incident:test-1"


@pytest.mark.asyncio
async def test_failure_injection_db_interruption_readiness_503(app_instance, client: AsyncClient):
    with patch("app.api.health.AsyncSession.execute", side_effect=RuntimeError("DB connection lost")):
        r = await client.get("/health/ready")
        assert r.status_code == 503


# --- 8. Additional Critical-Path, Worker, Metrics & Rollback Coverage ---

@pytest.mark.asyncio
async def test_sla_resolve_warning_and_breach_and_workers(app_instance):
    from app.workers.runner import outbox_worker_loop, sla_worker_loop
    import asyncio

    factory = get_session_factory()
    now = datetime.now(timezone.utc)
    async with factory() as db:
        fincore = (await db.execute(select(Client).where(Client.slug == "fincore"))).scalar_one()
        inc_res_warn = Incident(
            incident_key="INC-RES-WARN",
            title="Resolve Near Breach",
            description="",
            client_id=fincore.id,
            severity="P1",
            status="acknowledged",
            source="manual",
            affected_systems=[],
            version=1,
            created_at=now - timedelta(minutes=200),
            updated_at=now - timedelta(minutes=200),
            acknowledged_at=now - timedelta(minutes=195),
            ack_deadline=now - timedelta(minutes=185),
            resolve_deadline=now + timedelta(minutes=40),  # 200/240 = 83% > 75%
        )
        inc_res_breach = Incident(
            incident_key="INC-RES-BREACH",
            title="Resolve Breached",
            description="",
            client_id=fincore.id,
            severity="P1",
            status="investigating",
            source="manual",
            affected_systems=[],
            version=1,
            created_at=now - timedelta(minutes=250),
            updated_at=now - timedelta(minutes=250),
            acknowledged_at=now - timedelta(minutes=245),
            ack_deadline=now - timedelta(minutes=235),
            resolve_deadline=now - timedelta(minutes=10),
        )
        db.add_all([inc_res_warn, inc_res_breach])
        await db.commit()
        w_id, b_id = inc_res_warn.id, inc_res_breach.id

    # Run SLA worker loop for one iteration and stop
    stop_evt = asyncio.Event()
    t1 = asyncio.create_task(sla_worker_loop(stop_evt))
    await asyncio.sleep(0.15)
    stop_evt.set()
    await t1

    stop_evt2 = asyncio.Event()
    t2 = asyncio.create_task(outbox_worker_loop(stop_evt2))
    await asyncio.sleep(0.15)
    stop_evt2.set()
    await t2

    async with factory() as db2:
        rw = (await db2.execute(select(Incident).where(Incident.id == w_id))).scalar_one()
        rb = (await db2.execute(select(Incident).where(Incident.id == b_id))).scalar_one()
        assert rw.sla_resolve_warned is True
        assert rw.sla_resolve_breached is False
        assert rb.sla_resolve_breached is True


@pytest.mark.asyncio
async def test_metrics_client_filter_and_owner_filter(client: AsyncClient):
    token = await get_token(client, "analyst@incidentnexus.dev", "Analyst123!")
    headers = {"Authorization": f"Bearer {token}"}
    clients = (await client.get("/api/v1/clients", headers=headers)).json()
    fincore_id = next(c["id"] for c in clients if c["slug"] == "fincore")
    users = (await client.get("/api/v1/users", headers=headers)).json()
    lead_id = next(u["id"] for u in users if u["email"] == "lead@incidentnexus.dev")

    r_met = await client.get(f"/api/v1/metrics?client_id={fincore_id}", headers=headers)
    assert r_met.status_code == 200
    assert r_met.json()["total_incidents"] >= 1

    r_own = await client.get(f"/api/v1/incidents?owner_id={lead_id}", headers=headers)
    assert r_own.status_code == 200
    assert len(r_own.json()) >= 1


@pytest.mark.asyncio
async def test_failure_injection_transaction_rollback_on_patch_error(client: AsyncClient):
    token = await get_token(client, "analyst@incidentnexus.dev", "Analyst123!")
    headers = {"Authorization": f"Bearer {token}"}
    incidents = (await client.get("/api/v1/incidents", headers=headers)).json()
    inc = incidents[0]

    # Invalid owner_id during PATCH must not increment version or mutate status
    r_bad = await client.patch(
        f"/api/v1/incidents/{inc['id']}",
        headers=headers,
        json={"version": inc["version"], "status": "mitigated", "owner_id": "nonexistent-owner"},
    )
    assert r_bad.status_code == 400
    r_check = await client.get(f"/api/v1/incidents/{inc['id']}", headers=headers)
    assert r_check.json()["version"] == inc["version"]
    assert r_check.json()["status"] == inc["status"]


@pytest.mark.asyncio
async def test_outbox_unsupported_channel_and_attachment_oversize(client: AsyncClient, monkeypatch):
    factory = get_session_factory()
    async with factory() as db:
        row = NotificationOutbox(
            incident_id=None,
            recipient_user_id=None,
            recipient_email="x@incidentnexus.dev",
            channel="sms_unsupported",
            event_type="assignment",
            subject="Bad channel",
            body="Test",
            status="pending",
            is_read=True,
            attempts=0,
            next_retry_at=datetime.now(timezone.utc),
        )
        db.add(row)
        await db.commit()
        row_id = row.id
        await process_outbox_batch(db)
        reloaded = (
            await db.execute(select(NotificationOutbox).where(NotificationOutbox.id == row_id).execution_options(populate_existing=True))
        ).scalar_one()
        assert reloaded.status == "dead_letter"

    # Oversize attachment -> 400
    monkeypatch.setenv("MAX_ATTACHMENT_BYTES", "10")
    get_settings.cache_clear()
    try:
        token = await get_token(client, "analyst@incidentnexus.dev", "Analyst123!")
        headers = {"Authorization": f"Bearer {token}"}
        incidents = (await client.get("/api/v1/incidents", headers=headers)).json()
        r_big = await client.post(
            f"/api/v1/incidents/{incidents[0]['id']}/attachments",
            headers=headers,
            files={"file": ("big.txt", b"0123456789ABCDEF", "text/plain")},
        )
        assert r_big.status_code == 400
    finally:
        monkeypatch.delenv("MAX_ATTACHMENT_BYTES", raising=False)
        get_settings.cache_clear()


@pytest.mark.asyncio
@pytest.mark.parametrize("status_val", ["open", "acknowledged", "investigating", "mitigated", "resolved", "closed"])
async def test_all_six_lifecycle_statuses_filterable(client: AsyncClient, status_val):
    token = await get_token(client, "viewer@incidentnexus.dev", "Viewer123!")
    r = await client.get(f"/api/v1/incidents?status={status_val}", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200


@pytest.mark.asyncio
@pytest.mark.parametrize("sev", ["P1", "P2", "P3", "P4"])
async def test_all_four_severities_create_and_compute_sla(client: AsyncClient, sev):
    token = await get_token(client, "analyst@incidentnexus.dev", "Analyst123!")
    headers = {"Authorization": f"Bearer {token}"}
    clients = (await client.get("/api/v1/clients", headers=headers)).json()
    r = await client.post(
        "/api/v1/incidents",
        headers=headers,
        json={"title": f"Sev {sev} SLA test", "client_id": clients[0]["id"], "severity": sev, "affected_systems": []},
    )
    assert r.status_code == 201
    assert r.json()["ack_deadline"] < r.json()["resolve_deadline"]


@pytest.mark.asyncio
async def test_ws_sync_message_and_inactive_user_rejected(app_instance):
    factory = get_session_factory()
    async with factory() as db:
        u = (await db.execute(select(User).where(User.email == "viewer@incidentnexus.dev"))).scalar_one()
        u.is_active = False
        await db.commit()
        inactive_token = create_access_token(u.id, u.role, u.email, u.full_name)

    with TestClient(app_instance) as sync_client:
        with pytest.raises(Exception):
            with sync_client.websocket_connect(f"/ws/incidents?token={inactive_token}"):
                pass

        token = sync_client.post(
            "/api/v1/auth/login",
            json={"email": "analyst@incidentnexus.dev", "password": "Analyst123!"},
        ).json()["access_token"]

        with sync_client.websocket_connect(f"/ws/incidents?token={token}&room=board") as ws:
            _ = ws.receive_json()
            ws.send_json({"type": "sync", "since_seq": 0})
            sync_msg = ws.receive_json()
            assert sync_msg["type"] == "sync.response"


@pytest.mark.asyncio
async def test_create_incident_invalid_owner_400_and_worker_error_resilience(app_instance, client: AsyncClient):
    import asyncio
    from app.workers.runner import outbox_worker_loop, sla_worker_loop

    token = await get_token(client, "analyst@incidentnexus.dev", "Analyst123!")
    headers = {"Authorization": f"Bearer {token}"}
    clients = (await client.get("/api/v1/clients", headers=headers)).json()

    r_bad_owner = await client.post(
        "/api/v1/incidents",
        headers=headers,
        json={"title": "Bad Owner", "client_id": clients[0]["id"], "severity": "P3", "owner_id": "missing-owner"},
    )
    assert r_bad_owner.status_code == 400

    stop_evt = asyncio.Event()
    with patch("app.workers.runner.evaluate_sla_states", side_effect=RuntimeError("transient")):
        t1 = asyncio.create_task(sla_worker_loop(stop_evt))
        await asyncio.sleep(0.05)
        stop_evt.set()
        await t1

    stop_evt2 = asyncio.Event()
    with patch("app.workers.runner.process_outbox_batch", side_effect=RuntimeError("transient")):
        t2 = asyncio.create_task(outbox_worker_loop(stop_evt2))
        await asyncio.sleep(0.05)
        stop_evt2.set()
        await t2
