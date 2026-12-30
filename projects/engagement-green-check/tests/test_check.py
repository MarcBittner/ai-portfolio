import copy

from fastapi.testclient import TestClient

from green_check.api import app
from green_check.data import SAMPLE

client = TestClient(app)


def review(body):
    return client.post("/api/review", json=body)


def test_green_that_the_records_do_not_support_is_disputed():
    out = review(SAMPLE).json()
    rows = {r["id"]: r for r in out["rows"]}
    assert rows["M1"]["evidence"] == "green" and not rows["M1"]["findings"]
    assert rows["M2"]["evidence"] == "amber"
    assert rows["M3"]["evidence"] == "red"
    assert "Waits for M3" in str(rows["M4"]["findings"])
    assert {"Not in the statement of work.", "No owner."} <= {f["what"] for f in rows["M5"]["findings"]}
    assert out["summary"] == {"overall": "red", "disputed": 4, "claimed_green": 5, "hit": 1, "due": 2, "slip": 12}
    assert out["gaps"] == ["S4 Weekly margin report"]
    assert "M3 Quote-reading agent (red)" in out["note"]


def test_handover_needs_every_check():
    body = copy.deepcopy(SAMPLE)
    body["sow"].pop("S4")
    body["milestones"] = [body["milestones"][0]]
    body["sow"] = {"S1": "Data"}
    assert not review(body).json()["ready"]
    body["extra"] = ["runbook", "client_owner", "support"]
    assert review(body).json()["ready"]


def test_wrong_input_names_the_milestone_and_field():
    body = copy.deepcopy(SAMPLE)
    body["milestones"][2]["due"] = ""
    r = review(body)
    assert r.status_code == 422 and r.json()["detail"].startswith("milestone 3 due:")
    body["milestones"] = []
    assert review(body).status_code == 422
