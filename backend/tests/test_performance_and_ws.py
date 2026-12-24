import time
import pytest
from starlette.testclient import TestClient

from tests.conftest import get_token


def test_websocket_two_clients_presence_and_live_update(app_instance):
    """Verify two concurrent WebSocket clients receive presence and incident updates <2s."""
    with TestClient(app_instance) as sync_client:
        t1 = sync_client.post(
            "/api/v1/auth/login",
            json={"email": "analyst@incidentnexus.dev", "password": "Analyst123!"},
        ).json()["access_token"]
        t2 = sync_client.post(
            "/api/v1/auth/login",
            json={"email": "lead@incidentnexus.dev", "password": "Analyst123!"},
        ).json()["access_token"]

        clients = sync_client.get("/api/v1/clients", headers={"Authorization": f"Bearer {t1}"}).json()
        client_id = clients[0]["id"]

        with sync_client.websocket_connect(f"/ws/incidents?token={t1}&room=board") as ws1:
            msg1 = ws1.receive_json()
            assert msg1["type"] == "presence.update"
            assert len(msg1["viewers"]) == 1

            with sync_client.websocket_connect(f"/ws/incidents?token={t2}&room=board") as ws2:
                msg2 = ws2.receive_json()
                assert msg2["type"] == "presence.update"
                assert len(msg2["viewers"]) == 2

                # Create incident via REST and measure broadcast delivery latency
                start = time.perf_counter()
                r_create = sync_client.post(
                    "/api/v1/incidents",
                    headers={"Authorization": f"Bearer {t1}"},
                    json={
                        "title": "Live WebSocket Broadcast Test",
                        "client_id": client_id,
                        "severity": "P2",
                        "affected_systems": ["api-01"],
                    },
                )
                assert r_create.status_code == 201

                # ws2 should receive incident.created after ws1's presence update
                received = None
                for _ in range(5):
                    evt = ws2.receive_json()
                    if evt.get("type") == "incident.created":
                        received = evt
                        break
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                assert received is not None
                assert received["incident_id"] == r_create.json()["id"]
                assert elapsed_ms < 2000.0


@pytest.mark.asyncio
async def test_api_throughput_and_latency_benchmark(client):
    """Measure API latency for incident creation, listing, and metrics."""
    token = await get_token(client, "analyst@incidentnexus.dev", "Analyst123!")
    headers = {"Authorization": f"Bearer {token}"}
    clients = (await client.get("/api/v1/clients", headers=headers)).json()
    client_id = clients[0]["id"]

    create_times_ms = []
    for idx in range(15):
        t0 = time.perf_counter()
        resp = await client.post(
            "/api/v1/incidents",
            headers=headers,
            json={
                "title": f"Benchmark Incident #{idx}",
                "client_id": client_id,
                "severity": "P3",
                "affected_systems": ["bench-node"],
            },
        )
        assert resp.status_code == 201
        create_times_ms.append((time.perf_counter() - t0) * 1000.0)

    t_list = time.perf_counter()
    r_list = await client.get("/api/v1/incidents", headers=headers)
    assert r_list.status_code == 200
    list_ms = (time.perf_counter() - t_list) * 1000.0

    t_met = time.perf_counter()
    r_met = await client.get("/api/v1/metrics", headers=headers)
    assert r_met.status_code == 200
    metrics_ms = (time.perf_counter() - t_met) * 1000.0

    avg_create = sum(create_times_ms) / len(create_times_ms)
    max_create = max(create_times_ms)
    print(f"\n[BENCHMARK] create_avg={avg_create:.2f}ms create_max={max_create:.2f}ms list={list_ms:.2f}ms metrics={metrics_ms:.2f}ms")
    assert avg_create < 500.0
    assert list_ms < 500.0
    assert metrics_ms < 500.0
