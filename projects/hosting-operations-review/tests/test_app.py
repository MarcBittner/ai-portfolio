import pytest
from fastapi.testclient import TestClient

from hostops import ai, data, rules
from hostops.app import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client.post("/api/reset")


def change(view, key):
    return next(c for c in view["changes"] if c["id"] == key)


def test_error_budget_and_freeze():
    services = {s["id"]: s for s in client.get("/api/overview").json()["services"]}
    assert services["state-feed"]["budget_minutes"] == 216
    assert services["state-feed"]["state"] == "frozen"
    assert services["evv"]["state"] == "healthy"
    assert "Burn-rate alerts" in services["scheduling"]["missing"]


def test_change_without_rollback_or_budget_is_refused():
    r = client.post("/api/changes/CHG-214/approve")
    assert r.status_code == 409
    assert "No rollback step" in r.json()["detail"] and "Error budget is spent" in r.json()["detail"]
    client.put("/api/changes/CHG-214/rollback", json={"rollback": "Point the feed back at the old storage"})
    assert client.post("/api/changes/CHG-214/approve").status_code == 409


def test_rollback_step_unblocks_a_change():
    client.put("/api/changes/CHG-215/rollback", json={"rollback": " "})
    assert client.post("/api/changes/CHG-215/approve").status_code == 409
    client.put("/api/changes/CHG-215/rollback", json={"rollback": "Turn the flag off"})
    view = client.post("/api/changes/CHG-215/approve").json()
    assert change(view, "CHG-215")["status"] == "approved"
    assert client.post("/api/changes/CHG-215/approve").status_code == 409


def test_savings_close_the_budget_gap():
    before = client.get("/api/overview").json()["spend"]
    assert before["gap"] == 8500
    after = client.post("/api/savings/nonprod").json()["spend"]
    assert after["gap"] == 1600
    assert client.post("/api/savings/nonprod").json()["spend"]["gap"] == 8500


def test_alarm_thresholds_follow_the_target():
    text = client.get("/api/services/evv/alarms").json()["terraform"]
    assert "threshold           = 0.0144" in text and "threshold           = 0.006" in text
    assert client.get("/api/services/nope/alarms").status_code == 404


def test_template_update_without_a_model():
    u = client.post("/api/incidents/INC-88/update").json()
    assert u["source"] == "Standard template (no model)"
    assert data.INCIDENTS[0]["next_step"] in u["text"]


def test_model_draft_is_checked():
    incident = data.INCIDENTS[0]
    good = f"{incident['severity']}: {incident['impact']}. Next: {incident['next_step']}."
    assert ai.status_update(incident, "x", lambda *_: (good, "m"))["source"] == "m"
    claimed = ai.status_update(incident, "x", lambda *_: (good + " It is resolved.", "m"))
    assert claimed["checked"] == "Model draft claimed the incident is over"
    listed = ai.status_update(incident, "x", lambda *_: ("Severity: " + good, "m"))
    assert listed["checked"] == "Model draft was a list of fields, not a message"
    vague = ai.status_update(incident, "x", lambda *_: ("All is being looked at.", "m"))
    assert vague["source"] == "Standard template (no model)"


def test_budget_minutes():
    assert round(rules.budget_minutes(99.9), 1) == 43.2
