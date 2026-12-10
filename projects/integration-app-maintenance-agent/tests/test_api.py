from fastapi.testclient import TestClient

from appcare.api import app

c = TestClient(app)


def test_pages_and_lists():
    assert c.get("/health").json()["ok"]
    assert "Integration app maintenance agent" in c.get("/").text
    assert len(c.get("/api/tickets").json()) == 5
    assert len(c.get("/api/runbooks").json()) == 5
    assert c.get("/api/runbook/shop").status_code == 200
    assert c.get("/api/runbook/nope").status_code == 404


def test_approval_follows_the_verdict():
    ok = c.post("/api/tickets/APP-101/repair").json()["manifest"]
    assert c.post("/api/tickets/APP-101/approve", json=ok).status_code == 200
    partner = c.post("/api/tickets/APP-102/repair").json()["manifest"]
    assert c.post("/api/tickets/APP-102/approve", json=partner).status_code == 409
    broken = c.get("/api/tickets").json()[0]["manifest"]
    assert c.post("/api/tickets/APP-101/approve", json=broken).status_code == 409


def test_unknown_fields_are_refused():
    m = c.get("/api/tickets").json()[0]["manifest"]
    assert c.post("/api/tickets/APP-101/check", json={**m, "run": "rm"}).status_code == 422


def test_model_endpoint_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert c.post("/api/tickets/APP-101/model").json() == {"ok": False, "source": "no model answered"}
