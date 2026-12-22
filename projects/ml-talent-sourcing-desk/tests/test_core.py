import pytest
from fastapi.testclient import TestClient

from sourcedesk import ai, core
from sourcedesk.app import app
from sourcedesk.boolean import BadQuery, compile_query
from sourcedesk.data import POOL, REQS

client = TestClient(app)


def test_boolean_operators_phrases_and_word_edges():
    q = compile_query('(llm OR "language model") evaluation NOT intern -sales')
    assert q("Language model evaluation lead")
    assert not q("LLM evaluation intern")
    assert not q("llms evaluation")
    assert not q("llm evaluation, sales")


@pytest.mark.parametrize("bad", ["", "(llm", "llm)", "AND llm", "llm OR", '"llm'])
def test_boolean_rejects_broken_strings(bad):
    with pytest.raises(BadQuery):
        compile_query(bad)


@pytest.mark.parametrize("req_id", list(REQS))
def test_generated_search_finds_people_a_headline_search_misses(req_id):
    r = core.search(req_id, core.search_strings(req_id)["boolean"])
    assert r["beyond_profile"] > 0
    assert 0 < r["qualified"] <= r["qualified_in_pool"]


@pytest.mark.parametrize("req_id", list(REQS))
def test_every_requirement_dropped_widens_or_keeps_the_pool(req_id):
    m = core.market_map(req_id)
    assert all(c["qualified"] >= m["as_written"] for c in m["changes"])
    assert sum(s["qualified"] for s in m["segments"]) == m["as_written"]


def test_message_test_calls_luck_and_signal():
    assert core.message_test(62, 7, 58, 18)["verdict"].startswith("Use message B")
    assert core.message_test(20, 3, 20, 5)["verdict"].startswith("Keep testing")
    assert client.post("/api/test", json={"A": {"sent": 2, "replies": 3}, "B": {"sent": 2, "replies": 1}}).status_code == 422


def test_funnel_names_the_weakest_stage():
    assert core.funnel("research")["next_hour"].startswith("Replies are low")
    assert core.funnel("experiment")["next_hour"].startswith("Sourced people are waiting")


@pytest.mark.parametrize("text,reason", [
    ("Hi, we hire a Role X. Call?", "their work"),
    ('I liked "My Work". Call?', "the role"),
    ('"My Work" fits Role X, salary $200k', "pay"),
])
def test_model_draft_is_checked_and_replaced(text, reason):
    d = ai.draft("Ada", "My Work", "Role X", "Risk", chat=lambda *_: (text, "model"))
    assert reason in d["checked"] and d["source"].startswith("Template")
    assert "My Work" in d["text"]


def test_brief_blocks_handoff_until_every_requirement_is_shown():
    ready = core.qualified("fraud")[0]["id"]
    assert client.get(f"/api/brief/fraud/{ready}").json()["ready"]
    missing = next(p["id"] for p in POOL if not p["work"])
    body = client.get(f"/api/brief/fraud/{missing}").json()
    assert not body["ready"] and body["ask"]


def test_pages_and_errors():
    assert client.get("/health").json() == {"ok": True}
    assert "sourcing desk" in client.get("/").text
    assert client.post("/api/search", json={"req": "fraud", "query": "("}).status_code == 422
    assert client.get("/api/map/nope").status_code == 404
