import pytest
from fastapi.testclient import TestClient

from hirerun.main import app
from hirerun.sample import CHANGE_MESSAGE, OFFER_LETTER


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(app)


@pytest.fixture
def world(client):
    return client.get("/api/sample").json()["world"]


def act(client, world, action, **k):
    r = client.post("/api/act", json={"world": world, "action": action, **k})
    assert r.status_code == 200, r.text
    return r.json()


def view(d, h):
    return next(x for x in d["hires"] if x["id"] == h)


def kinds(d, h):
    return {s["step"]: s["kind"] for s in view(d, h)["steps"]}


def test_health_page_and_script(client):
    assert client.get("/health").status_code == 200
    assert "text/html" in client.get("/").headers["content-type"]
    assert "javascript" in client.get("/app.js").headers["content-type"]


def test_guided_path(client, world):
    d = act(client, world, "run", hire="h1")
    assert view(d, "h1")["ready"] and sum(r["system"] == "laptop" for r in view(d, "h1")["records"]) == 1
    d = act(client, d["world"], "approve", hire="h2", amount=128000)
    d = act(client, d["world"], "run", hire="h2")
    assert view(d, "h2")["ready"]
    read = client.post("/api/read", json={"world": d["world"], "text": CHANGE_MESSAGE, "hire": "h3"}).json()
    d = act(client, d["world"], "facts", hire="h3", facts={f["field"]: f["value"] for f in read["facts"]})
    k = kinds(d, "h3")
    assert k["laptop"] == "person" and k["loaner"] == "create" and k["payroll"] == "update"
    d = act(client, d["world"], "run", hire="h3")
    assert kinds(d, "h3")["loaner"] == "keep" and not view(d, "h3")["ready"]


def test_new_hire_from_a_letter(client, world):
    read = client.post("/api/read", json={"world": world, "text": OFFER_LETTER}).json()
    assert read["questions"] == []
    assert {f["field"] for f in read["facts"]} == {"name", "role", "manager", "start", "salary", "laptop"}
    d = act(client, world, "add", facts={f["field"]: f["value"] for f in read["facts"]}, amount=80000)
    assert view(act(client, d["world"], "run", hire="h4"), "h4")["ready"]


def test_a_letter_that_lacks_a_fact(client, world):
    r = client.post("/api/act", json={"world": world, "action": "add", "facts": {"name": "A B"}, "amount": 1000})
    assert r.status_code == 422 and "role" in r.json()["error"]


@pytest.mark.parametrize("body", [
    {"action": "run", "hire": "h9"}, {"action": "settle", "hire": "h1", "step": "people"}, {"action": "nonsense"},
    {"action": "fault", "step": "moon", "fault": "down"}, {"action": "facts", "hire": "h1", "facts": {"salary": -4}},
    {"action": "facts", "hire": "h1", "facts": {"start": "2026-10-01"}},
    {"action": "facts", "hire": "h1", "facts": {"role": "Pilot"}},
    {"action": "facts", "hire": "h1", "facts": {"approved": 9}}, {"action": "approve", "hire": "h2", "amount": 5},
])
def test_wrong_actions_get_a_sentence(client, world, body):
    r = client.post("/api/act", json={"world": world, **body})
    assert r.status_code in (409, 422) and len(r.json()["error"]) > 10


def test_a_damaged_world_is_refused(client, world):
    world["known"]["h1/people"] = ["PR-999"]
    assert client.post("/api/act", json={"world": world, "action": "run", "hire": "h1"}).status_code == 422
    assert client.post("/api/act", content=b"{", headers={"content-type": "application/json"}).status_code == 422


@pytest.mark.parametrize("text", ["", "   ", "x" * 5001])
def test_message_length(client, world, text):
    assert client.post("/api/read", json={"world": world, "text": text}).status_code == 422


def test_dead_model_address(client, world, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = client.post("/api/read", json={"world": world, "text": CHANGE_MESSAGE}).json()
    assert r["source"] == "rules" and "did not answer" in r["note"] and len(r["facts"]) == 2


def test_the_same_new_hire_is_not_added_twice(client, world):
    facts = {"name": "Petra Sund", "role": "Recruiter", "manager": "Rosa Benn", "start": "2026-11-23", "salary": 78000}
    d = act(client, world, "add", facts=facts, amount=80000)
    again = {"world": d["world"], "action": "add", "facts": {**facts, "name": "petra  sund"}, "amount": 80000}
    r = client.post("/api/act", json=again)
    assert r.status_code == 422 and "already" in r.json()["error"]
    d = act(client, d["world"], "facts", hire="h4", facts={"withdrawn": True})
    assert client.post("/api/act", json={**again, "world": d["world"]}).status_code == 200


def test_a_message_that_names_another_hire_is_questioned(client, world):
    def ask(hire):
        return client.post("/api/read", json={"world": world, "text": CHANGE_MESSAGE, "hire": hire}).json()["questions"]
    assert any("names Omar Lind" in q and "Tomas Reyes" in q for q in ask("h1"))
    assert ask("h3") == [] and ask("") == []


def test_a_first_name_alone_does_not_rename_the_hire(client, world, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model")
    monkeypatch.setattr("hirerun.model.gateway", lambda *a: (
        '{"facts": [{"field": "name", "value": "Omar", "quote": "Omar\'s current employer"}]}', "test"))
    r = client.post("/api/read", json={"world": world, "text": CHANGE_MESSAGE, "hire": "h3"}).json()
    assert r["source"] == "model" and r["facts"] == []


def test_send_again_is_offered_only_where_it_is_allowed(client, world):
    def offered(d):
        return next(s for s in view(d, "h1")["steps"] if s["step"] == "laptop")["repeatable"]
    assert offered(client.get("/api/sample").json())
    assert not offered(act(client, world, "facts", hire="h1", facts={"withdrawn": True}))
