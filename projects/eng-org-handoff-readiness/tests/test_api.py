import time

import pytest
from fastapi.testclient import TestClient

from eoh import api, gateway

client = TestClient(api.app)


def _wait(job):
    for _ in range(60):
        d = client.get(f"/api/job/{job}").json()
        if d["state"] != "pending":
            return d
        time.sleep(0.05)
    raise AssertionError("job stuck")


@pytest.fixture
def fake_gateway(monkeypatch):
    def make(text, tier="fallback"):
        monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": text, "tier": tier, "label": "t", "model": "m", "ms": 5})
    return make


def test_health_page_state():
    assert client.get("/health").json()["status"] == "ok"
    assert "Engineering org handoff readiness" in client.get("/").text
    assert len(client.get("/api/state").json()["fixes"]) == 8


def test_readiness_and_unknown_fix():
    r = client.post("/api/readiness", json={"done": ["S02:CRED"]}).json()
    assert r["milestones"][0]["n"] == 5
    assert client.post("/api/readiness", json={"done": ["S99:CRED"]}).status_code == 422


def test_gates_hiring_check():
    g = client.get("/api/gates").json()
    assert [e["verdict"] for e in g["eval"]] == ["ALLOW", "BLOCK"]
    assert client.get("/api/hiring").json()["interviewers"]
    c = client.get("/api/check").json()
    assert c["selftest_ok"] and all(x["ok"] for x in c["guards"])


def test_step_accept_reject_and_offline(fake_gateway):
    fake_gateway("Platform should name an owner and write the runbook.")
    d = _wait(client.post("/api/step/S08", json={"done": []}).json()["job"])
    assert d["ok"] is True and d["model"]["tier"] == "fallback"
    fake_gateway("Platform should waive the audit log.")
    d = _wait(client.post("/api/step/S08", json={"done": []}).json()["job"])
    assert d["ok"] is False and "rejected" in d["note"]
    fake_gateway("anything", tier="offline")
    d = _wait(client.post("/api/step/S08", json={"done": []}).json()["job"])
    assert d["ok"] is False and "offline tier" in d["note"]


def test_step_clean_system_has_no_job():
    assert client.post("/api/step/S05", json={"done": []}).json().get("job") is None


def test_decision_and_debrief(fake_gateway):
    fake_gateway("No agreement [D1a] and a leak was measured [D1c].")
    assert _wait(client.post("/api/decision/D1").json()["job"])["ok"] is True
    fake_gateway("Two votes before calibration, one after: no hire. Probe data modeling next.")
    assert _wait(client.post("/api/debrief/C1").json()["job"])["ok"] is True
    assert client.post("/api/debrief/C9").status_code == 404


def test_no_gateway(monkeypatch):
    monkeypatch.setattr(gateway, "URL", "")
    d = _wait(client.post("/api/decision/D1").json()["job"])
    assert d["ok"] is False and "not used" in d["note"]
