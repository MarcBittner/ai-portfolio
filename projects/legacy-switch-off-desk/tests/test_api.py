from fastapi.testclient import TestClient

from switchoff.api import app

c = TestClient(app)


def test_switch_off_is_refused_then_allowed():
    r = c.post("/api/switch-off", json={"system": "billing"})
    assert r.json()["allowed"] is False and len(r.json()["blockers"]) == 5
    ok = {
        "system": "billing", "version": "v1", "owner": "Billing", "documented": True,
        "moved": ["ledger-billing", "agent-billing", "letters-billing"], "fixed": ["cents", "orphans"],
    }
    assert c.post("/api/switch-off", json=ok).json()["allowed"] is True


def test_page_health_and_bad_input():
    assert "Legacy switch-off desk" in c.get("/").text
    assert c.get("/health").json() == {"ok": True}
    r = c.post("/api/plan", json={"system": "nope"})
    assert r.status_code == 422 and r.json()["detail"].startswith("system:")
    assert c.post("/api/build-or-buy", json={"years": 99}).status_code == 422
