import json

from fastapi.testclient import TestClient

from orderpreview.api import app

c = TestClient(app)
H = {"x-session": "t1"}


def test_health_and_page():
    assert c.get("/health").json()["status"] == "ok"
    assert "Trading copilot" in c.get("/").text


def test_stream_confirm_audit():
    r = c.post("/api/ask", json={"text": "buy 100 NOVA", "use_model": False}, headers=H)
    events = [json.loads(x) for x in r.text.splitlines()]
    assert events[0]["type"] == "step"
    pv = events[-1]
    body = {"preview_id": pv["preview_id"], "hash": pv["preview"]["hash"]}
    viewer = c.post("/api/confirm", json={**body, "role": "viewer"}, headers=H)
    assert viewer.status_code == 409
    first = c.post("/api/confirm", json=body, headers=H).json()
    second = c.post("/api/confirm", json=body, headers=H).json()
    assert first["order_id"] == second["order_id"] and second["replayed"]
    assert c.get("/api/audit", headers=H).json()["replay"]["ok"]
    assert not c.get("/api/audit/tamper", headers=H).json()["replay"]["ok"]


def test_sessions_are_separate():
    assert c.get("/api/state", headers={"x-session": "other"}).json()["orders"] == []


def test_unknown_guard():
    assert c.get("/api/eval?disable=nope").status_code == 422
