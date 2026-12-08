import time

import pytest
from fastapi.testclient import TestClient

from gct import api, gateway

client = TestClient(api.app)


def run(scn="release"):
    return client.post("/api/run", json={"scenario": scn}).json()


def test_health_state_and_page():
    assert client.get("/health").json()["status"] == "ok"
    s = client.get("/api/state").json()
    assert len(s["scenarios"]) == 3 and len(s["tests"]) == 17
    assert "Controls-as-code" in client.get("/").text


def test_run_waive_and_audit():
    r = run()
    assert r["gate"]["exit_code"] == 1 and r["findings"]
    f = r["findings"][0]
    w = client.post(f"/api/run/{r['id']}/waive", json={"test": f["test"], "resource": f["resource"], "reason": "accepted until fixed"}).json()
    assert len(w["gate"]["waived"]) == 1
    assert client.get("/api/audit").json()[0]["resource"] == f["resource"]
    assert client.post(f"/api/run/{r['id']}/waive", json={"test": "T01", "resource": "nope", "reason": "accepted until fixed"}).status_code == 404
    assert client.post("/api/run", json={"scenario": "zzz"}).status_code == 404


def test_selftest_endpoint():
    assert client.get("/api/selftest").json()["ok"] is True


def _wait(job):
    for _ in range(50):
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


def test_fix_draft_accepted_rejected_and_offline(fake_gateway):
    r = run()
    url = f"/api/run/{r['id']}/draft/T05/sg-bastion"
    fake_gateway("SSH is open to the world on sg-bastion [T05]. Platform should close it within 30 days.")
    d = _wait(client.post(url).json()["job"])
    assert d["ok"] and d["model"]["tier"] == "fallback"
    assert "T05/sg-bastion" in client.get(f"/api/run/{r['id']}").json()["drafts"]
    fake_gateway("Something about [T05] and 77 days.")
    assert not _wait(client.post(url).json()["job"])["ok"]
    fake_gateway("anything", tier="offline")
    assert "offline tier" in _wait(client.post(url).json()["job"])["note"]
    assert client.post(f"/api/run/{r['id']}/draft/T05/nope").status_code == 404


def test_ask_paths(fake_gateway, monkeypatch):
    r = run()
    a = client.post(f"/api/run/{r['id']}/ask", json={"question": "Are you FedRAMP authorized?"}).json()
    assert a["job"] is None and a["plan"]["kind"] == "authorization"
    fake_gateway("1 of 2 buckets pass and export-staging fails [T01]. The database passes [T07].")
    a = client.post(f"/api/run/{r['id']}/ask", json={"question": "Do you encrypt customer data at rest?"}).json()
    assert a["plan"]["kind"] == "evidence" and _wait(a["job"])["ok"]
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("gateway unreachable")))
    a = client.post(f"/api/run/{r['id']}/ask", json={"question": "Do you encrypt customer data at rest?"}).json()
    assert "Model not used" in _wait(a["job"])["note"]
