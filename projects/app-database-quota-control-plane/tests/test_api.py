import pytest
from fastapi.testclient import TestClient

from appdb import llm
from appdb.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def create(session):
    response = client.post("/api/apps", json={"name": "trivia-night", "description": "a trivia game with a leaderboard"}, headers={"x-session": session})
    assert response.status_code == 200
    return response.json()


def test_create_query_and_drills_leave_neighbour_working():
    made = create("s1")
    assert made["schema"]["source"] == "template"
    assert set(made["app"]["tables"]) == {"players", "scores"}
    base = f"/api/apps/{made['app']['id']}"
    headers = {"x-session": "s1"}
    rows = client.post(f"{base}/query", json={"sql": "SELECT * FROM players"}, headers=headers).json()["result"]["rows"]
    assert len(rows) == 5
    expected = {"runaway": "time_limit", "fill_disk": "storage_quota", "cross_tenant": "forbidden", "burst": "rate_limited"}
    for kind, code in expected.items():
        out = client.post(f"{base}/drill", json={"kind": kind}, headers=headers).json()
        assert out["code"] == code, out
        assert out["neighbour"]["ok"]
    assert client.post(f"{base}/query", json={"sql": "SELECT 1"}, headers=headers).status_code == 429


def test_sessions_do_not_see_each_others_apps():
    made = create("s2")
    response = client.post(f"/api/apps/{made['app']['id']}/query", json={"sql": "SELECT 1"}, headers={"x-session": "someone-else"})
    assert response.status_code == 404


def test_model_reply_is_used_only_if_it_builds(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://example.invalid")
    good = "```sql\nCREATE TABLE a (id INTEGER PRIMARY KEY, title TEXT);\nDROP TABLE a;\nCREATE TABLE b (id"
    monkeypatch.setattr(llm, "_gateway", lambda *a: (good, "free", "free model"))
    schema = llm.design("anything")
    assert schema.source == "model" and schema.statements == ["CREATE TABLE a (id INTEGER PRIMARY KEY, title TEXT)"]
    monkeypatch.setattr(llm, "_gateway", lambda *a: ("CREATE TABLE (broken;", "free", "free model"))
    assert llm.design("anything").source == "template"


def test_page_and_health():
    assert client.get("/health").json() == {"ok": True}
    assert "database as a service" in client.get("/").text
