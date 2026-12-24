from fastapi.testclient import TestClient

from plandesk import agent, delivery, llm
from plandesk.api import app

client = TestClient(app)
ALL = list(agent.FIXES)


def test_candidate_fails_until_every_fix_is_on():
    assert agent.suite(set(), False)["failed"] > 0
    assert agent.suite(set(ALL), False)["failed"] == 0
    for fix in ALL:
        assert agent.suite(set(ALL) - {fix}, False)["failed"] > 0, fix


def test_fourth_plan_needs_configuration_only():
    run = agent.suite(set(ALL), True)
    assert run["total"] == len(agent.CASES)
    assert run["failed"] == 0


def test_ship_is_refused_with_failures_or_no_approver():
    assert client.post("/api/ship", json={"approver": "Priya"}).status_code == 409
    assert client.post("/api/ship", json={"fixes": ALL}).status_code == 409
    assert client.post("/api/ship", json={"fixes": ALL, "approver": "Priya"}).json()["shipped"]


def test_medication_question_goes_to_a_pharmacist():
    case = next(c for c in agent.CASES if c[0] == "E-05")
    got, _ = agent.decide(case, agent.PLANS["cedar"], set(ALL))
    assert got == "pharmacist_review"


def test_moving_scope_never_makes_a_forecast_later():
    before = {c["id"]: c for c in delivery.board({}, {})["commitments"]}
    after = {c["id"]: c for c in delivery.board({}, {"C-3": 8})["commitments"]}
    assert after["C-3"]["forecast"] < before["C-3"]["forecast"]
    assert all(after[k]["forecast"] <= before[k]["forecast"] for k in before)


def test_missing_owner_is_named_and_can_be_assigned():
    assert delivery.board({}, {})["commitments"][0]["status"] == "no owner"
    assert delivery.board({"C-6": "Lee Chen"}, {})["commitments"][0]["owner"] == "Lee Chen"


def test_draft_with_new_number_or_promise_is_refused():
    facts = "Ride booking: forecast February 15, 8 items moved."
    assert llm.check("It is due February 15.", facts) == ""
    assert "date" in llm.check("It is due February 8.", facts)
    assert "number" in llm.check("It is 99 percent done.", facts)
    assert "promise" in llm.check("We guarantee it.", facts)


def test_update_without_a_model_shows_the_facts(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    body = client.post("/api/update", json={"client": "Prairie Mutual"}).json()
    assert body["by"] == "template"
    assert body["text"] == body["facts"]


def test_page_and_health():
    assert client.get("/health").json() == {"ok": True}
    assert "Release gate" in client.get("/").text
