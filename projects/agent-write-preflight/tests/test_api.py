"""The tour on the page, step by step, over HTTP."""
import pytest
from fastapi.testclient import TestClient

from preflight.api import app, worlds
from preflight.world import sample


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    with TestClient(app) as c:
        c.headers["x-sandbox"] = c.post("/api/sample/check").json()["state"]["sandbox"]
        yield c


def test_the_tour(client):
    first = client.post("/api/sample/check").json()
    assert first["report"]["headline"].startswith("2 of 6")
    state = client.post("/api/sample/run", json={"tool": "resolve_incident", "gated": False}).json()
    assert state["run"]["status"] == "done" and len(state["outbox"]) == 14 and state["children"]["open"] == 0
    assert state["run"]["acting"]["kind"] == "script"

    state = client.post("/api/sample/run", json={"tool": "resolve_incident", "gated": True}).json()
    assert state["run"]["status"] == "waiting" and state["outbox"] == [] and state["children"]["open"] == 14
    asked = state["approvals"][-1]
    client.post("/api/sample/link")
    state = client.post(f"/api/sample/approvals/{asked['id']}", json={"approve": True}).json()
    assert state["run"]["status"] == "waiting" and state["approvals"][0]["status"] == "void"
    assert "approved for 14 tickets, now 15" in state["run"]["steps"][-1]["result"]["message"]
    state = client.post(f"/api/sample/approvals/{state['approvals'][-1]['id']}", json={"approve": True}).json()
    assert state["run"]["status"] == "done" and len(state["outbox"]) == 15
    assert client.post(f"/api/sample/approvals/{asked['id']}", json={"approve": True}).status_code == 409

    source = sample("ServerLifecycle.js").decode()
    after = client.post("/api/sample/script", json={"name": "ServerLifecycle", "script": source}).json()
    row = next(t for t in after["report"]["tools"] if t["name"] == "update_server_record")
    assert row["verdict"] == "needs a gate" and "Monitoring" in row["effects"][0]["words"]
    client.post("/api/sample/reset")
    again = client.post("/api/sample/check").json()["report"]
    assert next(t for t in again["tools"] if t["name"] == "update_server_record")["verdict"] == "do not connect"


def test_a_declined_request_writes_nothing(client):
    state = client.post("/api/sample/run", json={"tool": "resolve_incident", "gated": True}).json()
    state = client.post(f"/api/sample/approvals/{state['approvals'][0]['id']}", json={"approve": False}).json()
    assert state["run"]["status"] == "handed over" and state["outbox"] == []


def test_a_script_from_a_visitor_that_never_ends_does_not_hold_the_app(client):
    loop = "var ServerLifecycle = Class.create(); ServerLifecycle.prototype = { initialize: function() {}, " \
           "statusChanged: function(s) { while (true) {} } };"
    assert client.post("/api/sample/script", json={"name": "ServerLifecycle", "script": loop}).status_code == 200
    state = client.post("/api/sample/run", json={"tool": "update_server_record"}).json()
    assert state["run"]["status"] == "handed over" and "stopped" in str(state["run"]["steps"])
    assert client.get("/health").status_code == 200


def test_visitors_do_not_see_each_other(client):
    client.post("/api/sample/run", json={"tool": "resolve_incident"})
    other = client.post("/api/sample/check", headers={"x-sandbox": ""}).json()["state"]
    assert other["outbox"] == [] and other["sandbox"] != client.headers["x-sandbox"]


def test_a_lost_sandbox_says_what_to_press_and_a_reset_brings_it_back(client):
    worlds.by_id.pop(client.headers["x-sandbox"])
    r = client.post("/api/sample/run", json={"tool": "resolve_incident"})
    assert r.status_code == 409 and "Reset sample data" in r.json()["detail"]
    client.headers["x-sandbox"] = client.post("/api/sample/reset").json()["state"]["sandbox"]
    assert client.post("/api/sample/run", json={"tool": "resolve_incident"}).status_code == 200


def test_a_second_action_while_the_agent_works_is_refused(client):
    busy = worlds.get(client.headers["x-sandbox"]).busy
    with busy:
        assert client.post("/api/sample/run", json={"tool": "resolve_incident"}).status_code == 409
    assert client.post("/api/sample/run", json={"tool": "resolve_incident"}).status_code == 200


@pytest.mark.parametrize("body", [{"tool": "nothing"}, {"tool": "resolve_incident", "task": 9}, {}])
def test_an_unknown_task_is_refused(client, body):
    assert client.post("/api/sample/run", json=body).status_code == 422
