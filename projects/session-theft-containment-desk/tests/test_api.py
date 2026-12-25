from fastapi.testclient import TestClient

from containdesk import api
from containdesk.api import app

c = TestClient(app)


def test_guided_path_with_timeout_and_recovery(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert c.get("/health").status_code == 200
    c.post("/api/reset")
    assert c.post("/api/close").status_code == 409
    state = c.post("/api/investigate").json()
    assert state["summary"]["source"] == "fixed rules, not a model"
    body = {"actions": [a["id"] for a in state["plan"]], "digest": state["digest"]}
    assert c.post("/api/approve", json=body).status_code == 200
    run = c.post("/api/run")
    assert run.status_code == 424 and "Mail" in run.json()["message"]
    refused = c.post("/api/close")
    assert refused.status_code == 409 and refused.headers["cache-control"] == "no-store" and "forwarding rule" in refused.json()["message"]
    assert c.post("/api/check").status_code == 200
    assert c.post("/api/close").json()["stage"] == "closed"
    assert c.post("/api/reset").json()["stage"] == "new"


def test_page_is_served():
    assert "Investigate" in c.get("/").text + c.get("/app.js").text


def test_two_visitors_do_not_touch_each_others_incident(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    a, b = {"x-visit": "a"}, {"x-visit": "b"}
    assert c.post("/api/investigate", headers=a).json()["stage"] == "investigated"
    assert c.get("/api/state", headers=b).json()["stage"] == "new"
    c.post("/api/reset", headers=b)
    assert c.get("/api/state", headers=a).json()["stage"] == "investigated"


def test_old_visits_are_dropped_and_start_again():
    for i in range(api.MAX_DESKS + 5):
        c.get("/api/state", headers={"x-visit": f"v{i}"})
    assert len(api.desks) == api.MAX_DESKS
    lost = c.post("/api/run", headers={"x-visit": "v0"})
    assert lost.status_code == 409 and "Press Investigate" in lost.json()["message"]


def test_a_reset_during_a_slow_investigation_wins(monkeypatch):
    h = {"x-visit": "slow"}

    def summarise(events, held):
        c.post("/api/reset", headers=h)
        return {"claims": [], "source": "s", "checked": "c"}

    monkeypatch.setattr(api.ai, "summarise", summarise)
    assert c.post("/api/investigate", headers=h).status_code == 409
    assert c.get("/api/state", headers=h).json()["stage"] == "new"


def test_wrong_input_gets_a_plain_message_and_the_state():
    c.post("/api/reset")
    for body in ({}, {"actions": ["x"] * 500, "digest": "d"}, {"actions": [], "digest": "d" * 9999}):
        r = c.post("/api/approve", json=body)
        assert r.status_code == 422 and "could not be read" in r.json()["message"] and r.json()["stage"] == "new"
    assert c.get("/api/state", headers={"x-visit": "v" * 5000}).status_code == 422
