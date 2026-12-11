import pytest
from fastapi.testclient import TestClient

from shipdesk import api, llm
from shipdesk.data import CHANGES
from shipdesk.engine import Session, ShipError, gate, rollout


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    api.sessions.clear()
    return TestClient(api.app)


@pytest.mark.parametrize("cid,expected", [("C-101", "self_serve"), ("C-102", "blocked"), ("C-103", "self_serve"), ("C-105", "blocked"), ("C-106", "needs_approval")])
def test_gate(cid, expected):
    assert gate(CHANGES[cid]["facts"]) == expected


@pytest.mark.parametrize("cid,outcome,last_step", [("C-101", "shipped", 100), ("C-103", "rolled_back", 5), ("C-104", "rolled_back", 25), ("C-107", "paused", 25)])
def test_rollout(cid, outcome, last_step):
    r = rollout(CHANGES[cid])
    assert (r["outcome"], r["steps"][-1]["traffic"]) == (outcome, last_step)


def test_blocked_change_cannot_ship_until_fixed():
    s = Session()
    with pytest.raises(ShipError):
        s.ship("C-102")
    s.fix("C-102")
    s.ship("C-102")
    assert s.results["C-102"]["outcome"] == "shipped"


def test_agent_cannot_approve_new_access():
    s = Session()
    with pytest.raises(ShipError):
        s.ship("C-106")
    with pytest.raises(ShipError) as exc:
        s.approve("C-106", "release-agent")
    assert exc.value.status == 403
    s.approve("C-106", "Sam")
    s.ship("C-106")
    assert s.snapshot()["tally"] == {"released": 1, "without_a_person": 0, "rolled_back": 0}


def test_fix_then_approval_still_required():
    s = Session()
    s.fix("C-105")
    assert s.view("C-105")["gate"] == "needs_approval"


def test_model_reply_must_be_backed_by_logs():
    s = Session()
    s.ship("C-103")
    view = s.view("C-103")
    assert llm.grounded("The workspace has no compute rate configured, so CostEstimator returns null.", view)
    assert not llm.grounded("The database ran out of connections.", view)
    assert not llm.grounded("CostEstimator failed for 9999 workspaces.", view)


def test_api_walk(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Ship it yourself" in client.get("/").text
    body = {"session": "t", "change": "C-103"}
    assert client.post("/api/ship", json=body).json()["change"]["rollout"]["outcome"] == "rolled_back"
    assert client.post("/api/explain", json=body).json()["label"].startswith("rule-written")
    assert client.post("/api/ship", json=body).status_code == 409
    assert client.get("/api/change", params={"session": "t", "change": "nope"}).status_code == 404
