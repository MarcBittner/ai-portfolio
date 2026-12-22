import pytest
from fastapi.testclient import TestClient

from opsdesk.api import app, desk

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    desk.reset()


def test_first_screen_states_the_problem():
    values = [h["value"] for h in client.get("/api/desk").json()["headline"]]
    assert values[:3] == ["7 of 9", "2", "3"]


def test_moving_weeks_clears_rotation_warnings():
    assert len(client.get("/api/desk").json()["warnings"]) == 1
    client.put("/api/rotation/1", json={"engineer": "mei"})
    assert client.put("/api/rotation/3", json={"engineer": "jordan"}).json()["warnings"] == []
    assert client.put("/api/rotation/9", json={"engineer": "mei"}).status_code == 404


def test_action_needs_an_owner_before_closing():
    assert client.patch("/api/actions/2", json={"done": True}).status_code == 409
    d = client.patch("/api/actions/2", json={"owner": "priya"}).json()
    assert d["headline"][1]["note"] == "0 with no owner"
    assert client.patch("/api/actions/2", json={"done": True}).json()["headline"][1]["value"] == "1"


def test_review_saves_files_and_updates_the_desk():
    good = client.get("/api/services/document-sync/files").json()
    r = client.post("/api/services/session-gateway/review", json=good).json()
    assert r["ready"] and r["desk"]["headline"][2]["value"] == "2"


def test_finding_becomes_one_action():
    body = {"title": "Add a readiness probe", "owner": "luis", "service": "licensing"}
    client.post("/api/actions", json=body)
    actions = client.post("/api/actions", json=body).json()["actions"]
    assert sum(a["title"] == body["title"] for a in actions) == 1


def test_goals_and_saved_one_on_one():
    d = client.post("/api/goals", json={"engineer": "priya", "title": "Own the queue alert"}).json()
    assert client.patch(f"/api/goals/{d['goals'][-1]['id']}", json={"progress": 50}).status_code == 200
    saved = client.post("/api/engineers/priya/one-on-one", json={"text": "Agreed next step"}).json()
    assert saved["one_on_ones"][0]["engineer"] == "priya"
    assert client.post("/api/engineers/nobody/one-on-one/draft").status_code == 404
