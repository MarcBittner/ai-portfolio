import xml.etree.ElementTree as ET

import pytest
from fastapi.testclient import TestClient

from relay.api import create_app

FIX = {"id": "det_id", "lat": "lat_e7", "lon": "lon_e7", "scale": 10_000_000}


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(str(tmp_path / "relay.db")))


def count(state, status):
    return sum(m["status"] == status for m in state["messages"])


def test_new_device_format_is_held_then_replayed(client):
    state = client.post("/api/receive").json()
    assert (count(state, "queued"), count(state, "rejected")) == (4, 2)
    assert "no field 'latitude'" in state["messages"][4]["reason"]
    state = client.post("/api/adapters/uas", json=FIX).json()
    assert (count(state, "queued"), count(state, "rejected")) == (6, 0)


def test_wrong_scale_is_rejected_not_plotted(client):
    client.post("/api/receive")
    state = client.post("/api/adapters/uas", json={**FIX, "scale": 1}).json()
    assert count(state, "rejected") == 2
    assert "outside -90 to 90" in state["messages"][4]["reason"]


def test_link_down_holds_thin_sends_urgent_first_up_sends_all(client):
    client.post("/api/receive")
    client.post("/api/adapters/uas", json=FIX)
    assert count(client.post("/api/send").json(), "delivered") == 0
    client.post("/api/link", json={"link": "thin"})
    state = client.post("/api/send").json()
    delivered = [m for m in state["messages"] if m["status"] == "delivered"]
    assert 0 < len(delivered) < 6
    assert {m["priority"] for m in delivered} == {1}
    client.post("/api/link", json={"link": "up"})
    assert count(client.post("/api/send").json(), "delivered") == 6


def test_cot_and_grpc_carry_the_same_position(client):
    client.post("/api/receive")
    detail = client.get("/api/messages/1").json()
    point = ET.fromstring(detail["cot"]).find("point")
    assert (point.get("lat"), point.get("lon")) == ("34.5121", "-116.4632")
    assert '"lat": 34.5121' in detail["grpc"]


def test_rest_ingest_dedupes_and_sessions_are_separate(client):
    body = {"source": "idcheck", "report": {"event_id": "X-1", "lat": 34.5, "lng": -116.4, "result": "refer"}}
    assert client.post("/api/v1/reports", json=body, headers={"X-Session": "a"}).json()["status"] == "queued"
    assert client.post("/api/v1/reports", json=body, headers={"X-Session": "a"}).json() == {"status": "duplicate"}
    assert client.get("/api/state", headers={"X-Session": "b"}).json()["messages"] == []


def test_bad_input_is_refused(client):
    assert client.post("/api/v1/reports", json={"source": "radio", "report": {}}).status_code == 409
    assert client.post("/api/link", json={"link": "fast"}).status_code == 422


def test_queue_survives_a_restart(tmp_path):
    path = str(tmp_path / "relay.db")
    TestClient(create_app(path)).post("/api/receive")
    assert len(TestClient(create_app(path)).get("/api/state").json()["messages"]) == 6


def test_field_report_lists_changes_and_notes(client):
    client.post("/api/receive")
    client.post("/api/adapters/uas", json=FIX)
    client.post("/api/notes", json={"who": "Team lead", "text": "Blocked routes first"})
    client.post("/api/link", json={"link": "up"})
    client.post("/api/send")
    report = client.get("/api/report").text
    assert "| Drone detector | 2 | 0 | 0 | 1 | 1 |" in report
    assert "lat = lat_e7" in report and "Blocked routes first" in report
