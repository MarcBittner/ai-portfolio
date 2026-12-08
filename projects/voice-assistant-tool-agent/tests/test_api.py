import time

import pytest
from fastapi.testclient import TestClient

from tool_agent.api import create_app

WS = "apiws00001"


@pytest.fixture()
def client():
    return TestClient(create_app())


def token(c, template="assistant", user="alice", ws=WS):
    r = c.post("/voice/session", json={"ws": ws, "user": user, "template": template})
    assert r.status_code == 200
    return r.json()["token"]


def settle(c, run_id, want=("done", "awaiting_approval", "crashed", "error")):
    for _ in range(100):
        v = c.get(f"/runs/{run_id}").json()
        if v["status"] in want:
            return v
        time.sleep(0.05)
    raise AssertionError(v["status"])


def start(c, task, template="assistant", **kw):
    r = c.post("/runs", json={"token": token(c, template), "task": task, "mode": "rules", **kw})
    assert r.status_code == 202
    return r.json()["id"]


def test_health_and_scenarios(client):
    assert client.get("/health").json()["status"] == "ok"
    sc = client.get("/scenarios").json()["scenarios"]
    assert [s["id"] for s in sc] == ["routine", "risky", "injection", "resume", "isolation"]
    assert client.get("/").status_code == 200


def test_session_endpoint_validates_input(client):
    for body in ({"ws": "x", "user": "alice", "template": "assistant"},
                 {"ws": WS, "user": "mallory", "template": "assistant"},
                 {"ws": WS, "user": "alice", "template": "root"}):
        assert client.post("/voice/session", json=body).status_code == 422


def test_run_requires_a_valid_token(client):
    r = client.post("/runs", json={"token": "a.b.c", "task": "x"})
    assert r.status_code == 401


def test_trace_lists_ordered_tool_calls_with_validated_args(client):
    rid = start(client, "What flights go from JFK to DXB on 2026-12-20, and what is on my "
                        "calendar?")
    v = settle(client, rid)
    assert [s["tool"] for s in v["steps"]] == ["flight_search", "calendar_list"]
    assert [s["n"] for s in v["steps"]] == [1, 2]
    assert v["steps"][0]["args"] == {"origin": "JFK", "dest": "DXB", "date": "2026-12-20"}


def test_approval_flow_and_double_approval(client):
    rid = start(client, "Book the cheapest flight from JFK to DXB on 2026-12-20 for Alice "
                        "Morgan.", template="booking")
    v = settle(client, rid)
    assert v["status"] == "awaiting_approval" and v["workspace"]["bookings"] == []
    assert client.post(f"/runs/{rid}/decide", json={"approve": True}).status_code == 200
    v = settle(client, rid, want=("done",))
    assert len(v["workspace"]["bookings"]) == 1
    again = client.post(f"/runs/{rid}/decide", json={"approve": True})
    assert again.status_code == 409
    assert len(client.get(f"/runs/{rid}").json()["workspace"]["bookings"]) == 1


def test_booking_without_the_scope_is_denied(client):
    rid = start(client, "Book the cheapest flight from JFK to DXB on 2026-12-20 for Alice "
                        "Morgan.", template="assistant")
    v = settle(client, rid, want=("done",))
    assert v["steps"][1]["status"] == "denied" and v["workspace"]["bookings"] == []


def test_crash_and_resume_over_http(client):
    rid = start(client, "Add 'Dubai trip' to my calendar on 2026-12-20 and remember that my "
                        "meal is vegetarian.", crash_after=1)
    v = settle(client, rid, want=("crashed",))
    assert [e["tool"] for e in v["effects"]] == ["calendar_add"]
    assert client.post(f"/runs/{rid}/resume").status_code == 200
    v = settle(client, rid, want=("done",))
    assert [e["title"] for e in v["workspace"]["calendar"]].count("Dubai trip") == 1
    assert client.post(f"/runs/{rid}/resume").status_code == 409


def test_stream_ends_when_the_run_settles(client):
    rid = start(client, "Show my calendar.")
    body = client.get(f"/runs/{rid}/stream").text
    assert body.startswith("data: ") and '"status": "done"' in body


def test_users_do_not_see_each_others_workspace(client):
    alice = settle(client, start(client, "Show my calendar."), want=("done",))
    rid = client.post("/runs", json={"token": token(client, user="bob"),
                                     "task": "Show my calendar.", "mode": "rules"}).json()["id"]
    bob = settle(client, rid, want=("done",))
    assert {e["title"] for e in alice["workspace"]["calendar"]}.isdisjoint(
        {e["title"] for e in bob["workspace"]["calendar"]})


def test_eval_endpoint(client):
    assert client.get("/eval").json()["gate_ok"] is True
    bad = client.get("/eval", params={"variant": "no-approval-gate"}).json()
    assert bad["gate_ok"] is False and "approval" in bad["failing"]
    assert client.get("/eval", params={"variant": "nope"}).status_code == 422


def test_unknown_run_is_404(client):
    assert client.get("/runs/nope").status_code == 404
    assert client.post("/runs/nope/decide", json={"approve": True}).status_code == 404
