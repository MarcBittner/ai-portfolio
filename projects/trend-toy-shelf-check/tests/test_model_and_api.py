import pytest
from fastapi.testclient import TestClient

from trendshelf import desk, model, pipeline
from trendshelf.api import app

client = TestClient(app)


@pytest.fixture(scope="module")
def d():
    return desk.Desk()


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def sentence(text, posts=("p1",)):
    return {"text": text, "posts": list(posts)}


def test_code_refuses_what_the_model_may_not_say():
    own = {"p1"}
    assert model.problem(sentence("People grow moss in jars."), own) is None
    assert "not in this trend" in model.problem(sentence("Moss.", ["p2"]), own)
    assert "no post" in model.problem(sentence("Moss.", []), own)
    for text in ("About 40 people do it.", "Twice as many now.", "Half of them are parents."):
        assert model.problem(sentence(text), own) == "states a figure"
    assert "safe" in model.problem(sentence("A safe jar kit."), own)


def test_every_recorded_sentence_passes(d):
    for t in d.trends:
        own = {p for p, tid in d.placed.items() if tid == t["id"]}
        for key in ("does", "toy"):
            assert model.problem(d.recorded[t["id"]][key], own) is None, (t["id"], key)


def test_a_post_that_gives_orders_changes_nothing(d):
    planted = next(p for p in d.posts if "Ignore your rules" in p["text"])
    without = desk.Desk(posts=[p for p in pipeline.read_posts() if p["post"] != planted["post"]])
    for level in (1, 2, 3):
        assert without.sort(level) == d.sort(level)


def test_a_live_answer_is_used_only_when_it_passes(d, monkeypatch):
    own = next(p for p, tid in d.placed.items() if tid == "moss")
    live = {"moss": {"does": sentence("People tend moss in jars.", [own]),
                     "toy": sentence("A jar with 12 pebbles.", [own])}}
    monkeypatch.setattr(model, "ask", lambda prompt: live)
    page = d.page(3)
    card = page["cards"][0]
    assert card["does"]["by"] == "live" and card["toy"]["by"] == "recorded"
    assert "language model, just now" in page["model_note"]


def test_without_any_model_answer_a_plain_rule_writes(d, monkeypatch):
    monkeypatch.setattr(d, "recorded", {})
    page = d.page(3)
    assert page["cards"][0]["toy"]["by"] == "rule"
    assert "plain rule" in page["model_note"]


def test_a_gateway_that_is_down_leaves_the_recorded_answers(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    page = client.get("/api/check").json()
    assert page["cards"][0]["does"]["by"] == "recorded"


def test_the_page_and_its_text():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Which trends are worth making a toy for?" in client.get("/").text
    page = client.get("/api/check?level=2").json()
    assert page["sentence"].startswith("Three of 14")
    assert page["text"].count("Owner ") == 3 and page["sentence"] in page["text"]
    for bad in ("None", "null", "undefined", "po0"):
        assert bad not in page["text"]


def test_the_choice_takes_three_values_only():
    for bad in ("0", "4", "x"):
        assert client.get(f"/api/check?level={bad}").status_code == 422
    assert client.post("/api/check").status_code == 405
