import pytest
from fastapi.testclient import TestClient

from commitboard import ai, db, rules
from commitboard.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    db.reset()


def find(title, board=None):
    board = board or client.get("/api/board").json()
    return next(c for c in board["commitments"] if c["title"] == title)


def move(source="Applications", target="Clinical Integrations"):
    return client.post("/api/staffing/move", json={"source": source, "target": target})


def test_a_late_dependency_is_forecast_before_the_dependent_work_starts():
    item = find("Reminders timed from the clinic schedule")
    assert item["status"] == "Will miss" and item["week"] == 11
    assert item["cause"] == "Waits on Clinic record sync (Clinical Integrations), forecast week 9"
    assert client.get("/api/board").json()["totals"]["will_miss"] == 3


def test_one_staffing_move_clears_the_chain():
    board = move().json()
    assert board["totals"]["will_miss"] == 0
    assert find("Missed appointment outcome report", board)["status"] == "At risk"


def test_a_team_keeps_at_least_one_engineer():
    for _ in range(2):
        assert move("Data", "Messaging").status_code == 200
    assert move("Data", "Messaging").status_code == 409
    assert move("Data", "Data").status_code == 409


def test_renegotiation_records_notice_and_refuses_a_date_that_would_miss_again():
    item = find("Reminders timed from the clinic schedule")
    path = f"/api/commitments/{item['id']}/renegotiate"
    assert client.post(path, json={"due_week": 10, "reason": "record sync is late"}).status_code == 409
    board = client.post(path, json={"due_week": 11, "reason": "record sync is late"}).json()
    after = find(item["title"], board)
    assert (after["original_due"], after["due_week"], after["notice_weeks"], after["late_notice"]) == (10, 11, 7, False)


def test_notice_falls_back_to_the_template_and_is_refused_when_nothing_moves():
    item = find("Reminders timed from the clinic schedule")
    draft = client.post(f"/api/commitments/{item['id']}/notice").json()
    assert "week 10 to week 11" in draft["text"] and draft["source"] == "Standard template (no model)"
    ok = find("Campaign builder for clinic staff")
    assert client.post(f"/api/commitments/{ok['id']}/notice").status_code == 409


@pytest.mark.parametrize("text,why", [
    ("Record sync moves from week 8 to week 9.", ""),
    ("It moves from week 8 to week 9.", "Draft did not name the work"),
    ("Record sync moves to week 9.", "Draft did not state both weeks"),
    ("Record sync moves from week 8 to week 9, maybe week 12.", "Draft stated a week that is not on the board"),
    ("Work: Record sync\nOld date: week 8\nNew date: week 9", "Draft repeated the request instead of writing a notice"),
    ("Record sync has shipped. Week 8, week 9.", "Draft claimed something had shipped"),
])
def test_model_drafts_are_checked(text, why):
    assert ai.problem(text, "Record sync", 8, 9) == why
    result = ai.notice("Record sync", "Fewer misses", 8, 9, "staffing", chat=lambda *a: (text, "model"))
    assert (result["source"] == "model") == (why == "")


def test_owner_must_be_on_the_team_and_goals_are_recorded():
    board = client.get("/api/board").json()
    system = next(s for s in board["systems"] if s["name"] == "Carrier delivery receipts")
    person = {p["name"]: p["id"] for p in board["people"]}
    path = f"/api/systems/{system['id']}/owner"
    assert client.post(path, json={"person_id": person["Theo"]}).status_code == 409
    assert client.post(path, json={"person_id": person["Jo"]}).json()["totals"]["unowned"] == 1
    goal = {"goal": "Own carrier receipt monitoring"}
    assert client.post(f"/api/people/{person['Jo']}/goal", json=goal).json()["totals"]["no_goal"] == 2
    assert client.post(f"/api/people/{person['Jo']}/goal", json={"goal": "          "}).status_code == 422


def test_a_dependency_loop_is_an_error():
    rows = [{"id": i, "team": "a", "priority": i, "effort": 1, "due_week": 9, "title": "x"} for i in (1, 2)]
    with pytest.raises(ValueError):
        rules.forecast(rows, {"a": 1}, {1: [2]})
