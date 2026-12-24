from fastapi.testclient import TestClient

from containdesk.api import app

c = TestClient(app)


def test_guided_path_with_timeout_and_recovery(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert c.get("/health").status_code == 200
    c.post("/api/reset")
    assert c.post("/api/close").status_code == 409
    state = c.post("/api/investigate").json()
    assert state["summary"]["source"] == "Rules (no model)"
    body = {"actions": [a["id"] for a in state["plan"]], "digest": state["digest"]}
    assert c.post("/api/approve", json=body).status_code == 200
    run = c.post("/api/run")
    assert run.status_code == 424 and "Mail" in run.json()["message"]
    refused = c.post("/api/close")
    assert refused.status_code == 409 and "forwarding rule" in refused.json()["message"]
    assert c.post("/api/check").status_code == 200
    assert c.post("/api/close").json()["stage"] == "closed"
    assert c.post("/api/reset").json()["stage"] == "new"


def test_page_is_served():
    assert "Investigate" in c.get("/").text + c.get("/app.js").text
