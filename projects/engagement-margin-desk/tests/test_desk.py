import pytest
from fastapi.testclient import TestClient

from margin_desk.api import app
from margin_desk.data import ENGAGEMENTS
from margin_desk.engine import approver

client = TestClient(app)


def review(*actions, engagement="m365"):
    return client.post("/api/review", json={"engagement": engagement, "actions": list(actions)})


def test_unapproved_work_costs_margin_and_approval_restores_it():
    before = review().json()
    assert before["numbers"]["margin"] == 19.7 and before["health"] == "red"
    after = review({"do": "order", "item": "X1"}, {"do": "approve", "item": "X1"}).json()
    assert after["numbers"]["revenue"] - before["numbers"]["revenue"] == 60 * 185
    assert after["numbers"]["cost"] == before["numbers"]["cost"]
    assert after["numbers"]["margin"] > before["numbers"]["margin"]
    assert "Approve or decline X1" not in after["report"]


def test_declined_work_leaves_the_forecast():
    out = review({"do": "order", "item": "X1"}, {"do": "decline", "item": "X1"}).json()
    assert out["numbers"]["hours"] == review().json()["numbers"]["hours"] - 60


@pytest.mark.parametrize("action,words", [
    ({"do": "approve", "item": "X1"}, "no change order"),
    ({"do": "signoff", "item": "M3"}, "no acceptance criteria"),
    ({"do": "signoff", "item": "M4"}, "not forecast to finish"),
    ({"do": "order", "item": "X9"}, "there is no X9"),
    ({"do": "add", "what": "  ", "hours": 5}, "what: describe"),
])
def test_control_rules_refuse(action, words):
    out = review(action)
    assert out.status_code == 409 and words in out.json()["detail"]


def test_wrong_input_names_the_field():
    out = review({"do": "add", "what": "x", "hours": 9999})
    assert out.status_code == 422 and out.json()["detail"].startswith("hours:")


def test_signoff_moves_money_to_billed():
    n = review({"do": "signoff", "item": "M2"}).json()["numbers"]
    assert (n["billed"], n["billable"]) == (92000, 0)


def test_time_and_materials_stops_at_the_ceiling():
    out = review(engagement="network").json()
    assert out["numbers"]["revenue"] == ENGAGEMENTS["network"]["price"]
    assert any("$7,750 over the not-to-exceed" in f["what"] for f in out["findings"])
    raised = review({"do": "order", "item": "X1"}, {"do": "approve", "item": "X1"}, engagement="network").json()
    assert raised["numbers"]["revenue"] == 120000 + 48 * 175


def test_approval_limits():
    assert [approver(v) for v in (10000, 10001, 50001)] == ["Engagement manager", "Practice director", "Vice president, services"]


def test_schedule_csv_does_not_start_a_formula():
    out = review({"do": "criteria", "item": "M3", "what": '=1+1 "x"'}).json()
    assert '"\'=1+1 ""x"""' in out["schedule"]
