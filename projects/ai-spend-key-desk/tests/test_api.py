from fastapi.testclient import TestClient

from spendward.api import app

c = TestClient(app)


def test_health_and_page():
    assert c.get("/health").status_code == 200
    assert "AI spend and key desk" in c.get("/").text


def test_request_approval_gate():
    h = {"x-session": "t1"}
    q = c.post("/api/requests", json={"person": "priya", "text": "mid tier key for simulation, $400"}, headers=h).json()
    assert q["state"] == "needs_approval"
    url = f"/api/requests/{q['id']}/approve"
    assert c.post(url, json={"approver": "priya"}, headers=h).status_code == 403
    done = c.post(url, json={"approver": q["verdict"]["approver"]}, headers=h).json()
    call = {"key": done["key"], "model": "mid-tier"}
    assert c.post("/api/gateway", json=call, headers=h).json()["status"] == 200


def test_sessions_are_separate_and_offboard_is_gated():
    assert c.post("/api/offboard/priya", json={"approver": "priya"}).status_code == 403
    done = c.post("/api/offboard/priya", json={"approver": "sam"}, headers={"x-session": "a"}).json()
    assert done["live_after"] == []
    assert c.get("/api/offboard/priya", headers={"x-session": "b"}).json()["live_before"]


def test_negotiate_without_gateway_is_labelled():
    assert c.post("/api/negotiate", json={}).json()["tier"] == "offline"
