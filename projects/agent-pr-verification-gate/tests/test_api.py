from fastapi.testclient import TestClient

from pr_gate.api import app

c = TestClient(app)


def test_health_and_page():
    assert c.get("/health").json()["ok"]
    assert "verification gate" in c.get("/").text


def test_run_every_queued_pr_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    for p in c.get("/api/queue").json():
        r = c.post(f"/api/prs/{p['id']}/run", json={}).json()
        assert r["decision"]["lane"] == p["lane"]


def test_blocked_change_cannot_be_approved():
    assert c.post("/api/prs/PR-102/decide", json={"approve": True, "reason": "ship it"}).status_code == 409
    r = c.post("/api/prs/PR-107/decide", json={"approve": True, "reason": "reviewed"})
    assert r.json()["audit"][0]["outcome"] == "approved"
