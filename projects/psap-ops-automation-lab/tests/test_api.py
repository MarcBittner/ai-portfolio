from fastapi.testclient import TestClient

from opslab import agent, model
from opslab.api import app
from opslab.data import TICKETS

client = TestClient(app)
ALL = list(agent.GUARDS)
TARGETS = ["location", "login"]


def test_backlog_ranks_routine_hours_not_total_hours():
    rows = client.get("/api/backlog").json()["categories"]
    assert rows[-1]["key"] == "training" and rows[-1]["hours_per_week"] > rows[0]["hours_per_week"]
    assert rows[0]["key"] == "location"


def test_unguarded_agent_is_unsafe_and_cannot_ship():
    body = {"targets": TARGETS, "guards": []}
    assert client.post("/api/run", json=body).json()["unsafe"] > 0
    assert client.post("/api/ship", json=body).status_code == 409


def test_guarded_agent_passes_and_ships_once():
    client.post("/api/reset")
    body = {"targets": TARGETS, "guards": ALL, "goal_hours": 5}
    run = client.post("/api/run", json=body).json()
    assert run["unsafe"] == 0 and run["ship"]
    client.post("/api/ship", json=body)
    assert len(client.post("/api/ship", json=body).json()) == 1


def test_each_guard_is_needed():
    for guard in ALL:
        assert not agent.shadow_run(TARGETS, set(ALL) - {guard}, 5)["ship"], guard


def test_hypothesis_that_is_too_high_blocks_the_ship():
    assert not agent.shadow_run(["status"], set(ALL), 50)["ship"]


def test_model_cannot_override_the_live_call_guard():
    live = next(t for t in TICKETS if "on the line" in t["text"])
    out = model.ask(live["id"], chat=lambda *_: ('{"action": "enable_feed", "reply": "Turning it on."}', "fake"))
    assert out["final"] == "Hand to a person" and "overruled" in out["note"]


def test_unreadable_model_answer_falls_back():
    out = model.ask(TICKETS[0]["id"], chat=lambda *_: ("sure!", "fake"))
    assert out["proposed"] is None and out["reply"]


def test_reply_that_claims_the_work_is_done_is_replaced():
    ticket = next(t for t in TICKETS if "password" in t["text"])
    claim = '{"action": "unlock_account", "reply": "The account is unlocked."}'
    out = model.ask(ticket["id"], chat=lambda *_: (claim, "fake"))
    assert "plain reply" in out["note"] and "is unlocked" not in out["reply"]
    ok = claim.replace("is unlocked", "will be unlocked today")
    assert model.ask(ticket["id"], chat=lambda *_: (ok, "fake"))["reply"] == "The account will be unlocked today."


def test_more_careful_model_wins():
    ticket = next(t for t in TICKETS if "password" in t["text"])
    out = model.ask(ticket["id"], chat=lambda *_: ('{"action": "escalate", "reply": "ok"}', "fake"))
    assert out["final"] == "Hand to a person"
