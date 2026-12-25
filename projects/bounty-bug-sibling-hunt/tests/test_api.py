import pytest
from fastapi.testclient import TestClient

from siblinghunt.api import app, visits

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client.post("/api/reset")


def test_guided_path_over_http():
    assert client.get("/health").status_code == 200
    r = client.post("/api/gate", json={"on": True})
    assert r.status_code == 409 and "misses 6" in r.json()["detail"]
    assert client.post("/api/widen").json()["score"]["caught"] == 7
    assert client.post("/api/fix").json()["score"]["open"] == 0
    assert client.post("/api/gate", json={"on": True}).json()["gate"] is True
    s = client.post("/api/pulls/2297/safe-read").json()
    assert {p["number"]: p["verdict"] for p in s["pulls"]} == {2291: "can merge", 2294: "blocked", 2297: "can merge"}
    assert client.post("/api/reset").json()["score"] == {"known": 7, "caught": 1, "open": 7}


def test_bad_input():
    assert client.put("/api/rule", json={"on": ["nonsense"]}).status_code == 422
    assert client.post("/api/tools/none/fix").status_code == 404
    assert client.post("/api/pulls/1/safe-read").status_code == 404


def visit(name):
    return {"X-Visit": name}


def test_two_visitors_do_not_touch_each_other():
    client.get("/api/state", headers=visit("a"))
    client.get("/api/state", headers=visit("b"))
    assert client.post("/api/widen", headers=visit("a")).json()["score"]["caught"] == 7
    assert client.get("/api/state", headers=visit("b")).json()["score"]["caught"] == 1
    client.post("/api/reset", headers=visit("b"))
    assert client.get("/api/state", headers=visit("a")).json()["score"]["caught"] == 7


def test_an_action_on_a_copy_the_server_lost_says_so_and_does_nothing():
    r = client.post("/api/fix", headers=visit("lost"))
    assert r.status_code == 409 and "back at the start" in r.json()["detail"]
    assert client.get("/api/state", headers=visit("lost")).json()["score"]["open"] == 7
    assert client.post("/api/reset", headers=visit("lost-too")).status_code == 200


def test_old_visits_make_room_for_new_ones(monkeypatch):
    monkeypatch.setattr("siblinghunt.api.MAX_VISITS", 3)
    for i in range(8):
        client.get("/api/state", headers=visit(f"v{i}"))
    assert list(visits) == ["v5", "v6", "v7"]
    assert client.get("/api/state", headers=visit("x" * 5000)).status_code == 422


def test_answers_that_depend_on_the_visitor_are_not_cached():
    assert client.get("/api/state").headers["cache-control"] == "private, no-store"
    assert client.post("/api/fix", headers=visit("nobody")).headers["cache-control"] == "private, no-store"
