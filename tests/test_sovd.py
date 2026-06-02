"""
Integration tests for the BBS SOVD Server.
Requires the server to be running: uvicorn server.bbs_sovd_server:app --port 8740
"""

import pytest
import httpx

BASE = "http://localhost:8740/sovd/v1/components/bbs"


@pytest.fixture(scope="module")
def client():
    with httpx.Client(base_url="http://localhost:8740", timeout=5) as c:
        yield c


# ---------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------

def test_resource_tree(client):
    r = client.get("/sovd/v1")
    assert r.status_code == 200
    body = r.json()
    assert any(c["name"] == "bbs" for c in body["components"])


def test_bbs_component(client):
    r = client.get("/sovd/v1/components/bbs")
    assert r.status_code == 200
    body = r.json()
    assert set(body["capabilities"]) == {"data", "faults", "operations", "modes"}


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------

def test_supply_voltage(client):
    r = client.get(f"{BASE}/data/supply-voltage")
    assert r.status_code == 200
    body = r.json()
    assert body["unit"] == "V"
    assert isinstance(body["value"], float)


def test_set_alarm_volume_valid(client):
    r = client.put(f"{BASE}/data/alarm-volume", json={"value": 7})
    assert r.status_code == 200
    assert r.json()["value"] == 7


def test_set_alarm_volume_invalid(client):
    r = client.put(f"{BASE}/data/alarm-volume", json={"value": 99})
    assert r.status_code == 422


# ---------------------------------------------------------------------------
# Faults
# ---------------------------------------------------------------------------

def test_get_all_faults(client):
    r = client.get(f"{BASE}/faults")
    assert r.status_code == 200
    body = r.json()
    assert "faults" in body
    assert "count" in body


def test_get_faults_filter_status(client):
    r = client.get(f"{BASE}/faults", params={"status": "active"})
    assert r.status_code == 200
    body = r.json()
    assert all(f["status"] == "active" for f in body["faults"])


def test_clear_faults(client):
    r = client.delete(f"{BASE}/faults")
    assert r.status_code == 200
    assert r.json()["cleared"] >= 0


# ---------------------------------------------------------------------------
# Operations
# ---------------------------------------------------------------------------

def test_trigger_alarm(client):
    r = client.post(f"{BASE}/operations/trigger-alarm")
    assert r.status_code == 202
    body = r.json()
    assert body["status"] == "completed"
    assert "operationId" in body


def test_self_test_async(client):
    r = client.post(f"{BASE}/operations/self-test")
    assert r.status_code == 202
    body = r.json()
    op_id = body["operationId"]

    # Poll until done (server auto-completes after 3s)
    import time
    deadline = time.time() + 10
    while time.time() < deadline:
        sr = client.get(f"{BASE}/operations/{op_id}/status")
        assert sr.status_code == 200
        if sr.json()["status"] != "running":
            break
        time.sleep(0.5)
    assert sr.json()["status"] == "completed"


def test_operation_not_found(client):
    r = client.get(f"{BASE}/operations/00000000-0000-0000-0000-000000000000/status")
    assert r.status_code == 404


# ---------------------------------------------------------------------------
# Modes
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("mode", ["Normal", "Alarm", "Sleep"])
def test_mode_switch(client, mode):
    r = client.post(f"{BASE}/modes/activate", json={"mode": mode})
    assert r.status_code == 200
    assert r.json()["mode"] == mode


def test_mode_invalid(client):
    r = client.post(f"{BASE}/modes/activate", json={"mode": "Turbo"})
    assert r.status_code == 422
