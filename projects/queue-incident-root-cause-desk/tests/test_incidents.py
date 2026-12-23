import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from rootcause.analysis import findings, monitors, propose
from rootcause.api import app
from rootcause.incidents import BY_ID, INCIDENTS
from rootcause.sim import Settings, healthy, simulate

client = TestClient(app)
ROOT = Path(__file__).parents[1]

EXPECTED = {
    "late-campaign": "Lambda reserved concurrency is too low",
    "double-reminder": "Visibility timeout is shorter than one batch takes",
    "missing-clicks": "DynamoDB write capacity is too low",
}


@pytest.mark.parametrize("incident", INCIDENTS, ids=lambda i: i.id)
def test_each_incident_fails_for_its_cause_and_the_fix_holds(incident):
    rows = simulate(incident.settings, incident.traffic)
    assert not healthy(rows)
    assert findings(incident.settings, rows)[0]["cause"] == EXPECTED[incident.id]
    assert healthy(simulate(propose(incident), incident.traffic))


@pytest.mark.parametrize("incident", INCIDENTS, ids=lambda i: i.id)
def test_a_monitor_pages_before_the_customer_does(incident):
    fired = [m["fires_at"] for m in monitors(incident, incident.settings) if m["fires_at"] is not None]
    assert min(fired) < incident.ticket_minute


def test_messages_are_neither_lost_nor_invented():
    for incident in INCIDENTS:
        rows = simulate(incident.settings, incident.traffic)
        arrived = sum(r["arrived"] for r in rows)
        done = sum(r["processed"] for r in rows) + rows[-1]["dead"] + rows[-1]["waiting"]
        assert abs(arrived - done) <= len(rows)


def test_longer_visibility_alone_stops_duplicates():
    incident = BY_ID["double-reminder"]
    changed = incident.settings.model_copy(update={"visibility_timeout_s": 360})
    assert simulate(changed, incident.traffic)[-1]["duplicates"] == 0


def test_function_timeout_shorter_than_batch_is_reported():
    incident = BY_ID["double-reminder"]
    changed = incident.settings.model_copy(update={"function_timeout_s": 20, "visibility_timeout_s": 360})
    rows = simulate(changed, incident.traffic)
    assert findings(changed, rows)[0]["cause"] == "Function times out before the batch finishes"


def test_replay_api():
    incident = client.get("/api/incidents").json()[0]
    body = client.post(f"/api/incidents/{incident['id']}/replay", json=incident["proposed"]).json()
    assert body["after"]["healthy"] and "+reserved_concurrency" in body["terraform"]
    same = client.post(f"/api/incidents/{incident['id']}/replay", json=incident["settings"]).json()
    assert not same["after"]["healthy"] and "does not hold" in same["update"]


def test_api_rejects_bad_values_and_unknown_incidents():
    good = INCIDENTS[0].settings.model_dump()
    assert client.post("/api/incidents/late-campaign/replay", json={**good, "batch_size": 0}).status_code == 422
    assert client.post("/api/incidents/nope/replay", json=good).status_code == 404
    assert client.get("/health").status_code == 200
    assert "root cause" in client.get("/").text


def test_every_setting_is_a_terraform_variable():
    declared = set(re.findall(r'^variable "(\w+)"', (ROOT / "infra/variables.tf").read_text(), re.MULTILINE))
    assert set(Settings.model_fields) <= declared


def test_app_and_terraform_define_the_same_monitors():
    text = (ROOT / "infra/monitors.tf").read_text()
    for m in monitors(INCIDENTS[0], INCIDENTS[0].settings):
        assert m["name"] in text
        assert m["query"].split("{")[0] in text
