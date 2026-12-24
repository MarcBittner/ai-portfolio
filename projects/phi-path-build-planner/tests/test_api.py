import copy

import pytest
from fastapi.testclient import TestClient

from phipath.main import app

client = TestClient(app)


@pytest.fixture
def state(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    s = client.get("/api/sample").json()
    return {"weeks": s["weeks"], "costs": s["costs"], "projects": s["projects"]}


def test_sample_gives_the_plan_worked_by_hand(state):
    r = client.post("/api/plan", json=state).json()
    assert (r["plan"]["hours"], r["plan"]["weeks_used"], len(r["designs"])) == (310, 14, 7)
    first = r["designs"][0]
    assert first["findings"][0]["label_wrong"] and not first["error"]


def test_two_visitors_do_not_touch_each_other(state):
    mine, yours = copy.deepcopy(state), state
    mine["weeks"] = 0
    assert client.post("/api/plan", json=mine).json()["plan"]["hours"] == 30
    assert client.post("/api/plan", json=yours).json()["plan"]["hours"] == 310
    assert client.get("/api/sample").json()["weeks"] == 14


def test_one_unreadable_design_does_not_stop_the_others(state):
    state["projects"][6]["text"] = "name: [oops"
    r = client.post("/api/plan", json=state).json()
    assert r["designs"][6]["error"] and r["plan"]["hours"] == 280
    state["projects"][6]["text"] = state["projects"][0]["text"]
    assert "already" in client.post("/api/plan", json=state).json()["designs"][6]["error"]


def test_trying_a_fix_shows_what_closed_and_what_opened(state):
    text = state["projects"][5]["text"]
    r = client.post("/api/try", json={"text": text, "fixes": ["gateway"]}).json()
    assert [f["rule"] for f in r["closed"]] == ["no_agreement", "left_country"]
    assert [(f["rule"], f["at"]) for f in r["opened"]] == [("left_country", "shared_gateway")]
    r = client.post("/api/try", json={"text": text, "fixes": ["gateway", "second_country"]}).json()
    assert r["opened"] == r["left"] == [] and len(r["closed"]) == 2


@pytest.mark.parametrize("change", [
    {"weeks": -1}, {"weeks": 0.3}, {"weeks": 61}, {"weeks": "many"}, {"weeks": None}, {"projects": []},
    {"costs": {}}, {"projects": [{"id": "1", "text": "x", "choice": "maybe"}]},
    {"projects": [{"id": str(i), "text": "x", "choice": "plan"} for i in range(13)]},
])
def test_wrong_input_is_named_in_plain_words(state, change):
    r = client.post("/api/plan", json=state | change)
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_wrong_calls():
    assert client.post("/api/plan", content=b"{", headers={"content-type": "application/json"}).status_code == 422
    assert client.post("/api/plan", content=b"x" * 2_000_000).status_code == 413
    assert client.post("/api/try", json={"text": "x", "fixes": []}).status_code == 422
    assert client.post("/api/try", json={"text": "x", "fixes": ["magic"]}).status_code == 422
    assert client.get("/health").json() == {"status": "ok"}


def test_note_without_a_model(state):
    r = client.post("/api/note", json=state).json()
    assert r["source"] == "rules" and "LLM_GATEWAY_URL" not in r["reason"]
    state["projects"] = [{"id": "1", "text": "bad", "choice": "plan"}]
    assert client.post("/api/note", json=state).status_code == 422


def test_countries_are_written_out(state):
    text = client.post("/api/plan", json=state).json()["designs"][5]["findings"][1]["text"]
    assert "runs in the US" in text and "in Canada" in text


def test_us_law_is_cited_only_where_the_data_must_stay_in_the_us(state):
    r = client.post("/api/plan", json=state).json()["designs"]
    basis = {d["name"]: d["findings"][0]["basis"] for d in r if d["findings"]}
    assert basis["Visit note drafts"].startswith("HIPAA, 45 CFR 164.502(e)")
    assert basis["Triage notes, Canada"].startswith("House rule") and "45 CFR" not in basis["Triage notes, Canada"]


def test_a_broken_bracket_is_explained_without_parser_words(state):
    state["projects"][0]["text"] = "name: [oops"
    error = client.post("/api/plan", json=state).json()["designs"][0]["error"]
    assert "near line 1." in error and "stream end" not in error
