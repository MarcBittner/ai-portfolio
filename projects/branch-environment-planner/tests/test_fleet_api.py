import pytest
from fastapi.testclient import TestClient

from branchenv import llm
from branchenv.api import SAMPLES, app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def body(name, **over):
    s = {k: v for k, v in SAMPLES[name].items() if k != "title"}
    return {**s, **over}


def test_page_and_health():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Branch environments" in client.get("/").text


def test_blocked_sample_cannot_be_created_until_made_safe():
    p = client.post("/api/plan", json=body("agent")).json()
    assert p["safe"] == {"hours": 4, "data": "masked-clone"}
    assert client.post("/api/create", json=body("agent", session="a")).status_code == 400
    assert client.post("/api/create", json=body("agent", session="a", hours=4)).status_code == 200


def test_environment_deletes_itself_at_its_time_limit():
    client.post("/api/create", json=body("agent", session="b", hours=4))
    client.post("/api/create", json=body("pricing", session="b"))
    state = client.post("/api/advance", json={"session": "b", "hours": 4}).json()
    assert [e["branch"] for e in state["envs"]] == ["feature/live-card-value"]
    assert "time limit reached" in state["log"][0] and "0 left" in state["log"][0]


def test_sweep_removes_leftovers():
    assert client.get("/api/fleet", params={"session": "c"}).json()["leftover_monthly"] == 389
    assert client.post("/api/sweep", json={"session": "c"}).json()["leftover_monthly"] == 0


def test_plain_words_without_a_model():
    got = client.post("/api/read", json={"text": "An agent needs to change the loan database schema for 2 days"}).json()
    assert got["requester"] == "agent" and got["hours"] == 48 and got["source"] == "rules"
    assert "db/migrations/next.sql" in got["files"] and "services/lending/change.py" in got["files"]


def test_model_cannot_drop_a_guardrail_trigger(monkeypatch):
    reply = '{"requester":"engineer","hours":2,"areas":["search"],"data":"masked-clone"}'
    monkeypatch.setattr(llm, "_try", lambda *a: (reply, "test model"))
    got = llm.read_request("agent wants real customer data to debug search")
    assert got["requester"] == "agent" and got["data"] == "raw-clone" and got["source"] == "model"


def test_model_cannot_drop_a_schema_change(monkeypatch):
    reply = '{"requester":"agent","hours":24,"areas":["lending"],"data":"seed"}'
    monkeypatch.setattr(llm, "_try", lambda *a: (reply, "test model"))
    got = llm.read_request("An agent needs to test a loan schema change for a day")
    assert "db/migrations/next.sql" in got["files"] and got["data"] == "masked-clone"


def test_note_with_an_invented_number_is_rejected(monkeypatch):
    monkeypatch.setattr(llm, "_try", lambda *a: ("It costs $999.", "test model"))
    out = client.post("/api/note", json=body("pricing", session="d")).json()
    assert out["source"] == "rules" and "999" not in out["text"]
