import time

import pytest
from fastapi.testclient import TestClient

from rird import api, gateway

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
    assert "Repeat incident review desk" in client.get("/").text
    s = client.get("/api/state").json()
    assert len(s["incidents"]) == 13 and s["open_actions"][0]["id"] == "A01"


def test_incident_and_unknown():
    r = client.get("/api/incident/N1").json()
    assert r["verdict"] == "PROCESS" and "A01" in r["facts"]
    assert client.get("/api/incident/ZZ").status_code == 404


def test_lint_and_oncall_and_check():
    assert client.post("/api/lint", json={"text": "Be more careful."}).json()["ok"] is False
    assert len(client.get("/api/oncall").json()) == 5
    c = client.get("/api/check").json()
    assert c["eval"]["passed"] == c["eval"]["cases"] and all(r["ok"] for r in c["lint"] + c["guards"])


def test_draft_accepted(fake_gateway):
    fake_gateway("This repeats [P01] as [A01] stayed open. Verification adds the limit and a load test.")
    d = _wait(client.post("/api/draft/N1").json()["job"])
    assert d["ok"] and d["model"]["tier"] == "fallback"


def test_draft_rejected_is_shown(fake_gateway):
    fake_gateway("Human error again [P01] [A01]. Verification adds a limit.")
    d = _wait(client.post("/api/draft/N1").json()["job"])
    assert not d["ok"] and "blames" in d["note"] and d["text"]


def test_offline_tier_gives_no_draft(fake_gateway):
    fake_gateway("anything", tier="offline")
    d = _wait(client.post("/api/draft/N1").json()["job"])
    assert not d["ok"] and "offline tier" in d["note"] and "text" not in d


def test_gateway_down(monkeypatch):
    monkeypatch.setattr(gateway, "URL", "")
    d = _wait(client.post("/api/draft/N2").json()["job"])
    assert not d["ok"] and "Model not used" in d["note"]
