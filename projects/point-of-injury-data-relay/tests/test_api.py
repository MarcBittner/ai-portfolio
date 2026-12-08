from fastapi.testclient import TestClient

from relay.api import app

c = TestClient(app)


def test_health():
    assert c.get("/health").json()["ok"] is True


def test_index_served():
    assert "Point-of-injury" in c.get("/").text


def test_run_view_fhir_handoff_flow(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = c.post("/api/run", json={"fault": "tamper"}).json()
    assert d["casualties"]["ALPHA-1"]["sync"]["quarantined"]
    assert "records" not in d["casualties"]["ALPHA-1"]
    body = {"run": d["run"], "casualty": "ALPHA-1", "role": "records"}
    v = c.post("/api/view", json=body).json()
    assert v["subject"].startswith("P-") and v["audit_check"]["ok"]
    f = c.post("/api/fhir", json=body).json()
    assert f["problems"] == [] and f["observations"] == 12
    assert "ALPHA" not in str(f["bundle"])
    h = c.post("/api/handoff", json={**body, "role": "medic"}).json()
    assert h["tier"] == "offline" and h["audit"][-1]["action"] == "handoff"


def test_bad_inputs():
    assert c.post("/api/run", json={"fault": "nope"}).status_code == 422
    assert c.post("/api/view", json={"run": "x", "casualty": "ALPHA-1"}).status_code == 404
    r = c.post("/api/run", json={}).json()["run"]
    assert c.post("/api/view", json={"run": r, "casualty": "ALPHA-1", "role": "root"}).status_code == 422


def test_eval_endpoint():
    assert c.get("/api/eval").json()["detectors"]["persistent-si+trend"]["passes_gate"]
