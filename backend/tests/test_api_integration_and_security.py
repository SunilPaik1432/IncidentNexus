import asyncio
import json
import time

import pytest
from httpx import AsyncClient

from app.core.security import compute_webhook_signature
from tests.conftest import get_token


@pytest.mark.asyncio
async def test_health_endpoints(client: AsyncClient):
    r1 = await client.get("/health")
    assert r1.status_code == 200
    assert r1.json()["status"] == "ok"

    r2 = await client.get("/health/ready")
    assert r2.status_code == 200
    assert r2.json()["database"] == "connected"


@pytest.mark.asyncio
async def test_rbac_and_auth_enforcement(client: AsyncClient):
    # Unauthenticated rejected
    r_unauth = await client.get("/api/v1/incidents")
    assert r_unauth.status_code == 401

    viewer_token = await get_token(client, "viewer@incidentnexus.dev", "Viewer123!")
    analyst_token = await get_token(client, "analyst@incidentnexus.dev", "Analyst123!")
    admin_token = await get_token(client, "admin@incidentnexus.dev", "Admin123!")

    # Viewer can read incidents
    r_list = await client.get("/api/v1/incidents", headers={"Authorization": f"Bearer {viewer_token}"})
    assert r_list.status_code == 200
    assert len(r_list.json()) >= 4

    # Get a client ID
    clients = (await client.get("/api/v1/clients", headers={"Authorization": f"Bearer {viewer_token}"})).json()
    client_id = clients[0]["id"]

    # Viewer cannot create incident (403)
    r_viewer_create = await client.post(
        "/api/v1/incidents",
        headers={"Authorization": f"Bearer {viewer_token}"},
        json={"title": "Blocked", "client_id": client_id, "severity": "P3", "affected_systems": []},
    )
    assert r_viewer_create.status_code == 403

    # Analyst cannot create new users (403), Admin can (201)
    r_analyst_user = await client.post(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {analyst_token}"},
        json={"email": "new@incidentnexus.dev", "full_name": "New", "password": "Password123!", "role": "viewer"},
    )
    assert r_analyst_user.status_code == 403

    r_admin_user = await client.post(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"email": "new@incidentnexus.dev", "full_name": "New User", "password": "Password123!", "role": "viewer"},
    )
    assert r_admin_user.status_code == 201


@pytest.mark.asyncio
async def test_webhook_validation_creation_and_idempotency(client: AsyncClient):
    payload = {
        "external_id": "siem-evt-9901",
        "title": "Suspicious LSASS memory dump attempt",
        "description": "Sysmon Event ID 10 detected on fincore endpoint.",
        "client_slug": "fincore",
        "severity": "P1",
        "owner_email": "analyst@incidentnexus.dev",
        "affected_systems": ["wkst-09"],
    }
    raw = json.dumps(payload).encode("utf-8")
    ts = str(int(time.time()))

    # Invalid signature -> 401
    r_bad = await client.post(
        "/api/v1/webhooks/incidents",
        content=raw,
        headers={
            "Content-Type": "application/json",
            "X-Webhook-Timestamp": ts,
            "X-Webhook-Signature": "sha256=wrong",
            "Idempotency-Key": "idem-9901",
        },
    )
    assert r_bad.status_code == 401

    # Valid signature -> 201 Created
    sig = compute_webhook_signature("test-webhook-secret", ts, raw)
    r_ok = await client.post(
        "/api/v1/webhooks/incidents",
        content=raw,
        headers={
            "Content-Type": "application/json",
            "X-Webhook-Timestamp": ts,
            "X-Webhook-Signature": sig,
            "Idempotency-Key": "idem-9901",
        },
    )
    assert r_ok.status_code == 201, r_ok.text
    created_id = r_ok.json()["incident"]["id"]
    assert r_ok.json()["status"] == "created"

    # Idempotent replay -> 200 OK, same incident ID
    r_replay = await client.post(
        "/api/v1/webhooks/incidents",
        content=raw,
        headers={
            "Content-Type": "application/json",
            "X-Webhook-Timestamp": ts,
            "X-Webhook-Signature": sig,
            "Idempotency-Key": "idem-9901",
        },
    )
    assert r_replay.status_code == 200
    assert r_replay.json()["status"] == "idempotent_replay"
    assert r_replay.json()["incident"]["id"] == created_id


@pytest.mark.asyncio
async def test_optimistic_concurrency_and_attachments(client: AsyncClient):
    analyst_token = await get_token(client, "analyst@incidentnexus.dev", "Analyst123!")
    headers = {"Authorization": f"Bearer {analyst_token}"}

    clients = (await client.get("/api/v1/clients", headers=headers)).json()
    create_resp = await client.post(
        "/api/v1/incidents",
        headers=headers,
        json={
            "title": "Concurrency & Attachment Test",
            "description": "Testing version conflicts and uploads",
            "client_id": clients[0]["id"],
            "severity": "P2",
            "affected_systems": ["web-01"],
        },
    )
    assert create_resp.status_code == 201
    inc_id = create_resp.json()["id"]

    # Optimistic concurrency: two updates with stale version=1 -> first succeeds (200), second conflicts (409)
    r1 = await client.patch(
        f"/api/v1/incidents/{inc_id}",
        headers=headers,
        json={"version": 1, "status": "acknowledged"},
    )
    r2 = await client.patch(
        f"/api/v1/incidents/{inc_id}",
        headers=headers,
        json={"version": 1, "status": "investigating"},
    )
    statuses = sorted([r1.status_code, r2.status_code])
    assert statuses == [200, 409]

    # Disallowed attachment extension -> 400
    r_bad_file = await client.post(
        f"/api/v1/incidents/{inc_id}/attachments",
        headers=headers,
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert r_bad_file.status_code == 400

    # Valid attachment upload & download with path-traversal name sanitized
    r_good_file = await client.post(
        f"/api/v1/incidents/{inc_id}/attachments",
        headers=headers,
        files={"file": ("../../ioc_list.txt", b"198.51.100.42\n", "text/plain")},
    )
    assert r_good_file.status_code == 201
    att_id = r_good_file.json()["id"]
    assert ".." not in r_good_file.json()["original_filename"]

    r_dl = await client.get(f"/api/v1/incidents/{inc_id}/attachments/{att_id}/download", headers=headers)
    assert r_dl.status_code == 200
    assert r_dl.headers.get("x-content-type-options") == "nosniff"
    assert r_dl.content == b"198.51.100.42\n"
