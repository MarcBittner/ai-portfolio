from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gaincheck.main import UPKEEP, create_app

ALL = {"dropped": True, "copies": True, "groups": True, "price": True}
TIMEOUT = ["Agent with tools", "look up supplier: timed out"]


@pytest.fixture
def api(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(create_app(Path("/nowhere")))


def ask(api, path="/api/judge", **body):
    r = api.post(path, json={"settings": {"upkeep": UPKEEP}} | body)
    assert r.status_code == 200, r.text
    return r.json()


def test_sample_walk_as_the_readme_tells_it(api):
    r = ask(api)
    assert (r["headline"], r["raw"]["Agent with tools"]) == ("Highest score so far: Agent with tools", 97.7)
    r = ask(api, checks={"dropped": True})
    assert r["headline"] == "Highest score so far: Single model call"
    assert r["evidence"]["dropped"]["by"] == {"Agent with tools": 33}
    r = ask(api, checks={"dropped": True, "copies": True})
    assert len(r["evidence"]["copies"]) == 18
    r = ask(api, checks=ALL)
    assert r["headline"] == "Pilot: Single model call, with a person checking"
    assert r["advice"]["clean_cases_needed"] == 48


def test_fixing_the_agents_timeouts_only_pays_when_a_mistake_is_dear(api):
    r = ask(api, checks=ALL, fix=TIMEOUT)
    agent = next(o for o in r["advice"]["others"] if o["name"] == TIMEOUT[0])
    assert (r["advice"]["pick"], agent["kind"], agent["points"] > 5) == ("Single model call", "no_gain", True)
    dear = ask(api, checks=ALL, fix=TIMEOUT, settings={"upkeep": UPKEEP, "wrong_cost": 20})
    agent = next(o for o in dear["advice"]["others"] if o["name"] == TIMEOUT[0])
    assert (agent["kind"], agent["more_groups"]) == ("open", 42)


def test_note_uses_the_rules_when_no_model_is_there(api, monkeypatch):
    r = ask(api, "/api/note", checks=ALL)
    assert r["by"] == "rules" and all(c["ok"] for c in r["checks"])
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert "did not answer" in ask(api, "/api/note", checks=ALL)["why"]


def test_a_note_never_tells_a_best_case_as_a_result(api):
    assert ask(api, "/api/note", checks=ALL, fix=TIMEOUT)["text"] == ask(api, "/api/note", checks=ALL)["text"]


def test_faults_come_back_as_sentences(api):
    r = api.post("/api/judge", json={"runs": "nonsense"})
    assert (r.status_code, "column" in r.json()["detail"]) == (422, True)
    assert api.post("/api/judge", json={"settings": {"wrong_cost": -1}}).status_code == 422
    assert api.post("/api/judge", content=b"x" * 2_600_000).status_code == 413


def test_answers_are_not_cached_and_health_is_up(api):
    assert api.post("/api/judge", json={}).headers["cache-control"] == "private, no-store"
    assert api.get("/health").json() == {"status": "ok"}


def test_own_log_does_not_touch_the_next_visitor(api):
    own = "approach,case,outcome\nx,c1,right\nx,c2,wrong\n"
    assert ask(api, runs=own)["approaches"][0]["name"] == "x"
    assert len(ask(api)["approaches"]) == 4
