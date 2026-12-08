from fastapi.testclient import TestClient

from ccuplan.api import app
from ccuplan.samples import SAMPLES

c = TestClient(app)
TEXT = SAMPLES[0]["text"]


def test_health_page_config():
    assert c.get("/health").status_code == 200
    assert "pre-scale" in c.get("/").text
    assert len(c.get("/api/config").json()["samples"]) == 4
    assert c.get("/api/eval").json()["gate"] == "pass"


def test_read_plan_approve_and_block():
    ev = c.post("/api/read", json={"text": TEXT}).json()["event"]
    body = {"text": TEXT, "event": ev, "sample": "streamer"}
    p = c.post("/api/plan", json=body).json()
    assert p["gate_ok"] and p["event"]["multiplier"] == 2.5
    assert c.post("/api/decide", json={**body, "decision": "approve"}).json()["status"] == "applied (simulated)"
    r = c.post("/api/decide", json={**body, "decision": "approve", "spot_share": 0.7})
    assert r.status_code == 409 and "spot" in r.json()["detail"]


def test_client_cannot_inject_a_multiplier():
    ev = {"kind": "streamer", "day": "Friday", "start_min": 19 * 60, "duration_min": 120, "multiplier": 5.0}
    assert c.post("/api/plan", json={"text": TEXT, "event": ev}).json()["event"]["multiplier"] == 2.5
