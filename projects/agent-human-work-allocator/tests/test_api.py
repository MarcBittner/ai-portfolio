import time

import pytest
from fastapi.testclient import TestClient

from ahwa import api, gateway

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


def test_health_and_page():
    assert client.get("/health").json()["status"] == "ok"
    assert "Agent and human work allocator" in client.get("/").text


def test_plan_force_and_validation():
    assert client.post("/api/plan", json={"force": {"W4": "drafted"}}).json()["blocked"]
    assert client.post("/api/plan", json={"scenarios": ["nope"]}).status_code == 422
    assert client.post("/api/plan", json={"force": {"W4": "robot"}}).status_code == 422


def test_intake_offline_keeps_baseline(fake_gateway):
    fake_gateway("", tier="offline")
    r = client.post("/api/intake", json={"text": "Show diagnosis codes from the injury report on the claim page"}).json()
    assert r["keyword"]["cls"] == "phi"
    d = _wait(r["job"])
    assert d["ok"] is False and "offline" in d["note"]


def test_intake_model_cannot_lower_data_class(fake_gateway):
    fake_gateway("initiative=claims; class=public; blast=low")
    r = client.post("/api/intake", json={"text": "Show diagnosis codes from the injury report on the claim page"}).json()
    d = _wait(r["job"])
    assert d["ok"] and d["raised"] and d["applied"]["cls"] == "phi"


def test_intake_bad_answer_rejected(fake_gateway):
    fake_gateway("sure, happy to help")
    r = client.post("/api/intake", json={"text": "Add dark mode to the quote page please"}).json()
    d = _wait(r["job"])
    assert d["ok"] is False and "form" in d["check"]


def test_board_accepts_faithful_and_rejects_compliance_claim(fake_gateway):
    from ahwa import draft, engine
    g = draft.guard_cases(engine.plan())
    fake_gateway(g[0]["text"])
    d = _wait(client.post("/api/board", json={}).json()["job"])
    assert d["ok"]
    fake_gateway(g[2]["text"])
    d = _wait(client.post("/api/board", json={}).json()["job"])
    assert d["ok"] is False and "compliance" in d["check"]


def test_check_endpoint():
    c = client.get("/api/check").json()
    assert c["selftest_ok"] and all(g["ok"] for g in c["guards"])


def test_intake_merge_keeps_cautious_values(fake_gateway):
    fake_gateway("initiative=broker; class=internal; blast=low")
    r = client.post("/api/intake", json={"text": "Adjusters read uploaded medical bills for treatment dates on the claim file"}).json()
    d = _wait(r["job"])
    assert d["applied"] == {"initiative": "claims", "cls": "phi", "blast": "medium"} and d["raised"]
