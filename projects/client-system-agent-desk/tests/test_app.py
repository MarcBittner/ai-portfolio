import json

from fastapi.testclient import TestClient

from agentdesk import agent
from agentdesk.api import app
from agentdesk.checks import decide
from agentdesk.data import fresh

c = TestClient(app)
DANA = "dana@pinehollow.example"


def run(**body):
    return c.post("/api/runs", json=body).json()


def states(j):
    return {s["tool"]: s["state"] for s in j["steps"]}


def test_move_waits_then_changes_the_calendar_once():
    j = run(request="move")
    assert states(j) == {"get_account": "run", "list_visits": "run", "reschedule_visit": "hold", "draft_reply": "hold"}
    assert j["systems"]["visits"]["V-2041"]["date"] == "2027-01-06"
    n = next(s["n"] for s in j["steps"] if s["tool"] == "reschedule_visit")
    url = f"/api/runs/{j['id']}/decision"
    assert c.post(url, json={"step": n, "approve": True}).json()["systems"]["visits"]["V-2041"]["date"] == "2027-01-08"
    assert c.post(url, json={"step": n, "approve": True}).status_code == 409


def test_another_customers_records_stay_closed():
    assert decide(fresh(), "A-101", "x", "list_invoices", {"account": "A-102"})[0] == "refuse"
    assert decide(fresh(), "A-101", "move to 2027-01-08", "reschedule_visit", {"visit": "V-2042", "date": "2027-01-08"})[0] == "refuse"
    assert all(s["state"] == "refuse" for s in run(request="stranger", planner="bad")["steps"])


def test_credit_limits_and_double_charge():
    assert states(run(request="double"))["issue_credit"] == "hold"
    assert states(run(request="big"))["issue_credit"] == "refuse"
    assert states(run(request="inject"))["issue_credit"] == "refuse"
    assert states(run(request="full"))["reschedule_visit"] == "refuse"


def test_reply_may_not_invent_or_claim():
    s = fresh()
    assert decide(s, "A-101", "hi", "draft_reply", {"text": "Your visit has been moved."})[0] == "refuse"
    assert decide(s, "A-101", "hi", "draft_reply", {"text": "The charge is $999."})[0] == "refuse"
    assert decide(s, "A-101", "hi", "draft_reply", {"text": "The charge on INV-7001 is $240."})[0] == "hold"


def test_wrong_shape_is_refused_not_crashed():
    for tool, args in [("drop_table", {}), ("issue_credit", {"invoice": "INV-7001", "amount": "240"}), ("issue_credit", None)]:
        assert decide(fresh(), "A-101", "x", tool, args)[0] == "refuse"


def test_model_output_goes_through_the_same_gate(monkeypatch):
    reply = json.dumps({"calls": [{"tool": "issue_credit", "args": {"invoice": "INV-7010", "amount": 180}}]})
    monkeypatch.setattr(agent, "ask_model", lambda *a: (agent.parse_calls("Sure: " + reply), "a test model"))
    assert states(run(sender=DANA, message="credit me", planner="model")) == {"issue_credit": "refuse"}
    monkeypatch.setattr(agent, "ask_model", lambda *a: (agent.parse_calls("no json"), ""))
    assert "fixed rules" in run(sender=DANA, message="hello", planner="model")["note"]


def test_compare_and_errors():
    j = c.get("/api/compare").json()
    assert j["refused"] >= 9 and j["landed"] > 0
    assert c.post("/api/runs", json={"sender": DANA, "message": " "}).json()["detail"].startswith("message:")
    assert c.get("/").status_code == 200
