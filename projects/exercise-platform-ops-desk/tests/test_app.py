import pytest
from fastapi.testclient import TestClient

from exerciseops import data, plan
from exerciseops.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def state():
    return client.get("/api/state").json()


def control(cid):
    return next(c for c in state()["controls"] if c["id"] == cid)


def exercise(eid):
    return next(e for e in state()["exercises"] if e["id"] == eid)


def test_seeded_exceptions():
    counts = {c["id"]: c["exceptions"] for c in state()["controls"]}
    assert counts == {"CC8.1": 1, "CC7.1": 0, "CC6.1": 1, "CC6.3": 1, "CC7.4": 0, "A1.3": 1}
    assert client.get("/health").status_code == 200


def test_exercise_is_ready_after_drill_and_review():
    assert len(exercise("EX-311")["blockers"]) == 2
    client.post("/api/systems/scoring-db/drill")
    review = {"cause": "Quota exhausted", "fix": "Alert at 70 percent", "owner": "Platform", "due": "2027-01-08"}
    assert client.post("/api/incidents/INC-93/close", json=review).status_code == 200
    assert exercise("EX-311")["ready"]
    assert client.post("/api/incidents/INC-93/close", json=review).status_code == 409


def test_slow_restore_creates_an_exception():
    before = control("A1.3")["exceptions"]
    client.post("/api/systems/image-registry/drill")
    assert control("A1.3")["exceptions"] == before + 1
    assert not exercise("EX-313")["ready"]


def test_release_gate():
    url = "/api/releases/REL-214/approve"
    assert "own release" in client.post(url, json={"approver": "dana"}).json()["detail"]
    blocked = client.post(url, json={"approver": "Lee"})
    assert blocked.status_code == 409 and "admin port" in blocked.json()["detail"]
    client.post("/api/releases/REL-214/use-fixed-plan")
    assert client.post(url, json={"approver": "Lee"}).status_code == 200
    assert control("CC8.1")["tested"] == 3
    assert client.post("/api/releases/REL-214/use-fixed-plan").status_code == 409


def test_plan_checks():
    delete = {"resource_changes": [{"address": "db", "type": "aws_db_instance", "change": {"actions": ["delete"]}}]}
    assert plan.check(delete)[0]["finding"].startswith("Deletes")
    assert len(plan.check(data.seed()["releases"][2]["plan"])) == 2
    assert plan.check(data.FIXED_PLAN) == []
    for bad in ({}, {"resource_changes": [1]}, {"resource_changes": [{"address": "a"}]}):
        with pytest.raises(ValueError):
            plan.check(bad)
    assert client.post("/api/releases/REL-214/plan", json={"plan": {}}).status_code == 422


def test_response_keeps_the_exception_and_reaches_the_export():
    body = {"control": "CC8.1", "ref": "REL-209", "text": "=Self approval; branch rule now requires a reviewer"}
    assert client.post("/api/responses", json=body).status_code == 200
    row = control("CC8.1")
    assert row["exceptions"] == 1 and row["status"] == "Exception, response recorded"
    assert "'=Self approval" in client.get("/api/evidence.csv").text
    assert client.post("/api/responses", json={**body, "ref": "REL-204"}).status_code == 404


def test_access_and_cost():
    client.post("/api/accounts/U-4/mfa")
    client.post("/api/accounts/U-5/disable")
    assert control("CC6.1")["exceptions"] == 0
    assert control("CC6.3")["exceptions"] == 1
    assert client.post("/api/environments/ENV-1/teardown").status_code == 409
    client.post("/api/environments/ENV-3/teardown")
    assert state()["spend"]["idle_usd"] == 2700
    assert "USD 2,700" in client.get("/api/report").text
