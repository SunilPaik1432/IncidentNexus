import time
from datetime import datetime, timedelta, timezone
import pytest
from sqlalchemy import select

from app.core.database import get_session_factory, reset_db_engine
from app.core.security import (
    compute_webhook_signature,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
    verify_webhook_signature,
)
from app.models.entities import Client, Incident, NotificationOutbox
from app.services.metrics_service import compute_metrics
from app.services.sla_service import evaluate_sla_states


def test_password_hashing_and_jwt():
    hashed = hash_password("SecretPass123!")
    assert hashed != "SecretPass123!"
    assert verify_password("SecretPass123!", hashed) is True
    assert verify_password("WrongPass", hashed) is False

    token = create_access_token("u-1", "analyst", "a@example.com", "Analyst")
    decoded = decode_access_token(token)
    assert decoded["sub"] == "u-1"
    assert decoded["role"] == "analyst"


def test_webhook_hmac_verification():
    body = b'{"title":"Alert"}'
    ts = str(int(time.time()))
    sig = compute_webhook_signature("test-webhook-secret", ts, body)
    ok, _ = verify_webhook_signature(sig, ts, body)
    assert ok is True

    ok_bad_sig, _ = verify_webhook_signature("sha256=invalid", ts, body)
    assert ok_bad_sig is False

    stale_ts = str(int(time.time()) - 1000)
    stale_sig = compute_webhook_signature("test-webhook-secret", stale_ts, body)
    ok_stale, _ = verify_webhook_signature(stale_sig, stale_ts, body)
    assert ok_stale is False


@pytest.mark.asyncio
async def test_sla_persistence_across_restart(app_instance):
    factory = get_session_factory()
    now = datetime.now(timezone.utc)

    async with factory() as db:
        fincore = (await db.execute(select(Client).where(Client.slug == "fincore"))).scalar_one()
        inc = Incident(
            incident_key="INC-SLA-TEST",
            title="SLA Restart Persistence Test",
            description="Testing SLA warning & breach persistence",
            client_id=fincore.id,
            severity="P1",
            status="open",
            source="manual",
            affected_systems=["core-db"],
            version=1,
            created_at=now - timedelta(minutes=13),
            updated_at=now - timedelta(minutes=13),
            ack_deadline=now + timedelta(minutes=2),  # 13/15 min elapsed (>75% near breach)
            resolve_deadline=now + timedelta(minutes=227),
        )
        db.add(inc)
        await db.commit()
        inc_id = inc.id

        # Evaluate SLA before restart -> should trigger near-breach warning
        updated = await evaluate_sla_states(db)
        assert updated >= 1

    # Simulate process restart by resetting DB engine/session factory
    reset_db_engine()
    factory_after = get_session_factory()
    async with factory_after() as db2:
        reloaded = (await db2.execute(select(Incident).where(Incident.id == inc_id))).scalar_one()
        assert reloaded.sla_ack_warned is True
        assert reloaded.sla_ack_breached is False

        # Advance deadline into past to simulate time passing across restart
        reloaded.ack_deadline = datetime.now(timezone.utc) - timedelta(seconds=5)
        await db2.commit()

        await evaluate_sla_states(db2)
        reloaded2 = (await db2.execute(select(Incident).where(Incident.id == inc_id))).scalar_one()
        assert reloaded2.sla_ack_breached is True

        # Verify persistent outbox notifications were enqueued
        outbox = (
            await db2.execute(select(NotificationOutbox).where(NotificationOutbox.incident_id == inc_id))
        ).scalars().all()
        assert any(o.event_type == "sla_near_breach" for o in outbox)
        assert any(o.event_type == "sla_breach" for o in outbox)


@pytest.mark.asyncio
async def test_metrics_mtta_mttr_calculation(app_instance):
    factory = get_session_factory()
    async with factory() as db:
        metrics = await compute_metrics(db)
        assert metrics.total_incidents >= 4
        assert metrics.mtta_minutes is not None
        assert metrics.mttr_minutes is not None
        assert metrics.mtta_minutes > 0
        assert metrics.mttr_minutes > metrics.mtta_minutes
