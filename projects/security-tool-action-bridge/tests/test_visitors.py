import http.client

import pytest
from fastapi.testclient import TestClient

from action_bridge import agent, api
from action_bridge.engine import Bridge

ANNA, BEN = {"x-visitor": "visitor-anna"}, {"x-visitor": "visitor-ben"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    api.visitors.clear()
    with TestClient(api.app) as c:
        yield c


def test_one_visitor_does_not_move_the_call_of_another(client):
    for who in (ANNA, BEN):
        client.get("/api/state", headers=who)
    client.post("/api/calls/call-1/agent-pick", headers=ANNA)
    client.post("/api/calls/call-1/run", json={"fault": "after"}, headers=ANNA)
    assert client.get("/api/state", headers=BEN).json()["calls"][0]["status"] == "waiting"
    client.post("/api/reset", headers=BEN)
    assert client.get("/api/state", headers=ANNA).json()["calls"][0]["status"] == "unknown"


def test_after_a_restart_the_visitor_is_told_and_gets_a_fresh_screen(client):
    late = client.post("/api/calls/call-1/read-back", headers=ANNA)
    assert late.status_code == 409
    assert "restarted" in late.json()["detail"]
    assert late.json()["calls"][0]["status"] == "waiting"
    assert "restarted" not in client.post("/api/calls/call-1/run", json={}, headers=ANNA).json()["detail"]


def test_old_visitors_are_dropped_so_memory_stays_bounded(client):
    for i in range(api.MAX_VISITORS + 5):
        client.get("/api/state", headers={"x-visitor": f"visitor-{i:05}"})
    assert len(api.visitors) == api.MAX_VISITORS


def test_visitor_name_is_checked(client):
    for bad in ("x" * 5000, "short", "has a space in it"):
        assert client.get("/api/state", headers={"x-visitor": bad}).status_code == 422


def test_answers_are_not_kept_by_a_shared_cache(client):
    assert client.get("/api/state", headers=ANNA).headers["cache-control"] == "private, no-store"


@pytest.mark.parametrize("error", [http.client.BadStatusLine("x"), http.client.IncompleteRead(b""), TimeoutError()])
def test_broken_gateway_answers_fall_back_to_the_rule(monkeypatch, error):
    def broken(*args, **kwargs):
        raise error

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.invalid")
    monkeypatch.setattr(agent.urllib.request, "urlopen", broken)
    bridge = Bridge()
    bridge.agent_pick("call-1")
    assert bridge.call("call-1").target == "dev-pf4k7q2m"
    assert "no answer" in bridge.call("call-1").picked_by


def test_a_person_who_picks_the_other_laptop_is_warned():
    bridge = Bridge()
    bridge.pick("call-1", "dev-pf2a9x0c")
    assert "No address lease ties it to the alert" in bridge.call("call-1").message
    bridge.pick("call-1", "dev-pf4k7q2m")
    assert "No address lease" not in bridge.call("call-1").message
