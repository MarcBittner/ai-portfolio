import pytest
from fastapi.testclient import TestClient

from releasegate.api import app
from releasegate.budget import allowed_bad_minutes, burn_rate, decide

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def verdicts(state):
    return {s["id"]: s["verdict"] for s in state["services"]}


def test_budget_arithmetic():
    assert allowed_bad_minutes(99.9) == pytest.approx(43.2)
    assert burn_rate(99.9, 0.864, 1) == pytest.approx(14.4)


def test_decision_boundaries():
    assert decide(99.9, 0, 0, False)["verdict"] == "ship"
    assert decide(99.9, 30, 0, False)["verdict"] == "canary"
    assert decide(99.9, 44, 0, False)["verdict"] == "hold"
    assert decide(99.9, 1, 1, False)["verdict"] == "hold"
    assert decide(99.9, 44, 0, True)["verdict"] == "canary"


def test_sample_board():
    assert verdicts(client.get("/api/state").json()) == {
        "screening-intake": "canary",
        "crisis-escalation": "hold",
        "care-team-worklist": "ship",
        "claims-feed": "canary",
    }


def test_outage_flips_a_service_to_hold_and_becomes_a_repeat():
    body = {"minutes": 15, "cause": "Expired API certificate"}
    state = client.post("/api/services/care-team-worklist/outages", json=body).json()
    assert verdicts(state)["care-team-worklist"] == "hold"
    assert any(r["cause"] == "Expired API certificate" and r["count"] == 2 for r in state["repeats"])


def test_outage_rejects_bad_input():
    assert client.post("/api/services/care-team-worklist/outages", json={"minutes": 0, "cause": "x y z"}).status_code == 422
    assert client.post("/api/services/nope/outages", json={"minutes": 5, "cause": "x y z"}).status_code == 404


def test_postmortem_covers_every_repeat():
    text = client.get("/api/incidents/INC-214/postmortem").text
    for incident in ("INC-214", "INC-221", "INC-230"):
        assert incident in text
    assert "335 bad minutes in 3 incidents, 78%" in text


def test_toil_reduction_is_tracked():
    before = client.get("/api/state").json()["toil"]
    after = client.post("/api/toil/evidence/automate").json()["toil"]
    assert before["reduction"] == 0
    assert after["hours_now"] == pytest.approx(before["hours_before"] - 9)
    assert after["reduction"] > 0


def test_terraform_uses_the_board_target():
    text = client.get("/api/services/crisis-escalation/terraform").text
    assert "target    = 99.95" in text
    assert "critical = 14.4" in text and "critical = 6" in text
    assert text.count("{") == text.count("}")


def test_page_and_health():
    assert "Ship or slow down?" in client.get("/").text
    assert client.get("/health").json() == {"status": "ok"}
