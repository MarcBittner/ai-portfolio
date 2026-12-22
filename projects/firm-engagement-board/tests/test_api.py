import pytest
from fastapi.testclient import TestClient

from firmboard import db
from firmboard.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    db.reset()


def find(name):
    return next(e for e in client.get("/api/board").json()["engagements"] if e["client"] == name)


def test_receiving_documents_unblocks_the_work():
    e = find("Alder Dental Group")
    assert e["stage"] == "Waiting on client" and e["risk"] == "at-risk"
    assert client.post(f"/api/tasks/{e['tasks'][0]['id']}/complete").status_code == 409
    for d in e["documents"]:
        if not d["received"]:
            e = client.post(f"/api/documents/{d['id']}/received").json()
    assert e["stage"] == "In progress"
    assert client.post(f"/api/tasks/{e['tasks'][0]['id']}/complete").json()["tasks"][0]["done"]


def test_tasks_complete_in_order():
    e = find("Dogwood Design Studio")
    assert client.post(f"/api/tasks/{e['tasks'][3]['id']}/complete").status_code == 409


def test_logged_time_adds_unbilled_value_at_the_staff_rate():
    e = find("Birch & Sons Roofing")
    after = client.post(f"/api/engagements/{e['id']}/time", json={"staff_id": 2, "hours": 2}).json()
    assert after["unbilled"] == pytest.approx(e["unbilled"] + 300)
    assert client.post(f"/api/engagements/{e['id']}/time", json={"staff_id": 2, "hours": -1}).status_code == 422
    assert client.post(f"/api/engagements/{e['id']}/time", json={"staff_id": 99, "hours": 1}).status_code == 422


def test_follow_up_and_errors():
    e = find("Cedar Street Cafe")
    assert "Point of sale export" in client.post(f"/api/engagements/{e['id']}/follow-up").json()["text"]
    done = find("Birch & Sons Roofing")
    assert client.post(f"/api/engagements/{done['id']}/follow-up").status_code == 409
    assert client.get("/api/engagements/999").status_code == 404
    assert client.get("/health").json()["database"] == "postgresql"
