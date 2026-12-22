import pytest
from fastapi.testclient import TestClient

from agentdesk.api import app, desk

client = TestClient(app)
GOOD = ["credit_return", "charge_handoff", "export_article", "cancel_first"]


@pytest.fixture(autouse=True)
def fresh():
    desk.reset()


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Support agent product desk" in client.get("/").text
    assert client.get("/app.js").status_code == 200


def test_calibration_reports_disagreement_and_fix():
    out = client.post("/api/review/C-2042", json={"correct": 1, "action": 0, "handoff": 0, "next_step": 0}).json()
    assert out["agreement"] == 75 and out["fix"] == "Escalation rule" and len(out["differ"]) == 1


def test_good_change_publishes():
    out = client.post("/api/test", json={"rules": GOOD}).json()
    assert out["publishable"] and out["passed"] == out["total"]
    assert client.post("/api/publish", json={"rules": GOOD}).status_code == 200


@pytest.mark.parametrize("trap", ["money_handoff", "goodwill"])
def test_rule_that_breaks_a_working_conversation_is_blocked(trap):
    res = client.post("/api/publish", json={"rules": [*GOOD, trap]})
    assert res.status_code == 409 and "would break" in res.json()["detail"]
    assert desk.live == []


def test_project_ships_only_after_its_change_is_live():
    ship = {"stage": "Shipped"}
    assert client.post("/api/roadmap/R-1/stage", json=ship).status_code == 409
    client.post("/api/publish", json={"rules": ["credit_return"]})
    assert client.post("/api/roadmap/R-1/stage", json=ship).status_code == 200
    assert client.get("/api/weekly").json()["shipped"] == ["Return credits for failed generations"]


def test_roadmap_ranking_follows_weights():
    by_revenue = client.get("/api/roadmap?volume=0&impact=0&revenue=10").json()
    by_volume = client.get("/api/roadmap?volume=10&impact=0&revenue=0").json()
    assert by_revenue[0]["id"] == "R-2" and by_volume[0]["id"] == "R-1"
    assert by_volume[-1]["id"] == "R-6"


def test_weekly_numbers_come_from_the_ticket_table():
    out = client.get("/api/weekly").json()
    last = out["weeks"][-1]
    assert last["tickets"] == 471 and last["containment"] + last["escalation"] == pytest.approx(100)
    assert out["drivers"][0]["topic"].startswith("Failed generation")


def test_broken_conversation_becomes_a_test_case():
    assert client.post("/api/case/C-2046").json()["cases"] == 9
    assert client.post("/api/case/C-2046").status_code == 409
    out = client.post("/api/test", json={"rules": GOOD}).json()
    assert out["rows"][-1]["passed"] is False and out["publishable"]


def test_product_brief_and_bad_input():
    assert "66 tickets" in client.get("/api/roadmap/R-5/brief").json()["volume"]
    assert client.get("/api/roadmap/R-6/brief").status_code == 409
    assert client.post("/api/test", json={"rules": ["nope"]}).status_code == 422
