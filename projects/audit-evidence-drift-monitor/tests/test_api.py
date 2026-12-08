import time

import pytest
from fastapi.testclient import TestClient

from aedm import api, gateway

client = TestClient(api.app)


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


def test_health_state_page_and_weeks():
    assert client.get("/health").json()["status"] == "ok"
    s = client.get("/api/state").json()
    assert len(s["controls"]) == 14 and len(s["weeks"]) == 4
    assert "Audit evidence drift monitor" in client.get("/").text
    w = client.get("/api/week/1").json()
    assert w["clusters"][0]["change"] == "CHG-418" and len(w["controls"]) == 14
    assert client.get("/api/week/9").status_code == 404
    assert len(client.get("/api/trend").json()) == 4


def test_check_endpoint():
    d = client.get("/api/check").json()
    assert d["selftest_ok"] and d["eval"]["ok"]


def test_owner_note_accepted_rejected_and_offline(fake_gateway):
    url = "/api/week/1/note/CHG-418"
    fake_gateway("Platform should re-apply the module settings to the buckets.")
    d = _wait(client.post(url).json()["job"])
    assert d["ok"] and d["model"]["tier"] == "fallback" and "CHG-418" in d["facts"]
    fake_gateway("Platform should fix it within 77 days.")
    assert not _wait(client.post(url).json()["job"])["ok"]
    fake_gateway("anything", tier="offline")
    assert "offline tier" in _wait(client.post(url).json()["job"])["note"]
    assert client.post("/api/week/1/note/nope").status_code == 404


def test_ask_paths(fake_gateway, monkeypatch):
    a = client.post("/api/week/3/ask", json={"question": "Is the company FedRAMP authorized?"}).json()
    assert a["job"] is None and a["plan"]["kind"] == "authorization"
    a = client.post("/api/week/3/ask", json={"question": "Provide your latest penetration test report"}).json()
    assert a["job"] is None and a["plan"]["kind"] == "no-evidence"
    fake_gateway("One bucket fails encryption [C03]. Platform owns the fix.")
    a = client.post("/api/week/3/ask", json={"question": "Show evidence that customer data in S3 is encrypted at rest"}).json()
    assert a["plan"]["kind"] == "evidence" and _wait(a["job"])["ok"]
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("gateway unreachable")))
    a = client.post("/api/week/3/ask", json={"question": "Show evidence that customer data in S3 is encrypted at rest"}).json()
    assert "Model not used" in _wait(a["job"])["note"]
