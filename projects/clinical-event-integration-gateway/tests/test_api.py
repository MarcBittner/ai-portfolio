from fastapi.testclient import TestClient

from event_gateway.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json() == {"ok": True}
    assert "Clinical event integration gateway" in c.get("/").text


def test_run_and_bad_mode():
    r = c.post("/api/run", json={"mode": "flaky"}).json()
    assert r["summary"]["applied"] == 12 and r["traces"]
    assert c.post("/api/run", json={"mode": "nope"}).status_code == 422


def test_websocket_streams_traces_then_summary():
    with c.websocket_connect("/ws/run") as ws:
        ws.send_json({"mode": "outage", "events": 6})
        kinds = []
        while True:
            m = ws.receive_json()
            kinds.append(m["type"])
            if m["type"] == "summary":
                break
    assert kinds[-1] == "summary" and kinds.count("trace") > 6


def test_plan_and_message_endpoints():
    assert len(c.post("/api/plan", json={}).json()["options"]) == 3
    assert c.post("/api/message", json={"message": "x", "version": "v9"}).status_code == 422
    assert c.post("/api/message", json={"message": "Why was I charged twice?"}).json()["label"] == "billing"
