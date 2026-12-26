import httpx
import pytest
from fastapi.testclient import TestClient

from dealplan import reply
from dealplan.main import app

client = TestClient(app)
FACTS = {"deal": "Regional bank, card collections", "region": "US Northeast", "decision": "redraw", "when": "",
         "reasons": ["AI voice calls out without recorded consent (TCPA, FCC ruling 24-17)."],
         "ways": ["Change the design: text first, the customer calls in."]}


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def model_says(monkeypatch, text):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test/")
    seen = []

    def post(url, **kw):
        seen.append(url)
        return httpx.Response(200, request=httpx.Request("POST", url),
                              json={"model": "stub", "choices": [{"message": {"content": text}}]})

    monkeypatch.setattr(reply.httpx, "post", post)
    return seen


def test_health():
    assert client.get("/health").status_code == 200


def test_without_a_model_the_rules_answer_and_say_so():
    r = client.post("/api/reply", json=FACTS)
    d = r.json()
    assert d["by"] == "rules" and "No AI model is connected" in d["note"]
    assert d["text"].startswith("Not as it is drawn: Regional bank, card collections gets no specialist hours")
    assert "text first, the customer calls in" in d["text"]
    assert r.headers["cache-control"] == "private, no-store"


def test_good_wording_is_used_under_the_planners_own_decision(monkeypatch):
    seen = model_says(monkeypatch, "Calls by an AI voice need consent first. Let customers call in from a text.")
    d = client.post("/api/reply", json=FACTS).json()
    assert seen == ["http://gateway.test/v1/chat/completions"]
    assert d["by"] == "model" and d["text"].startswith("Not as it is drawn") and "Let customers call in" in d["text"]


@pytest.mark.parametrize("text,why", [
    ("We can give you 6 hours next week.", "a number"), ("Give us four weeks for this.", "a number"),
    ("Give us fifteen weeks for this.", "a number"), ("It is worth a million to us.", "a number"),
    ("This design is compliant now.", "compliant"), ("", "empty"), ("word " * 200, "too long")])
def test_wording_that_adds_facts_is_thrown_away(monkeypatch, text, why):
    model_says(monkeypatch, text)
    d = client.post("/api/reply", json=FACTS).json()
    assert d["by"] == "rules" and why in d["note"]


def test_a_word_from_the_facts_may_be_used(monkeypatch):
    model_says(monkeypatch, "A payment approved by a code alone needs a second proof.")
    facts = {**FACTS, "reasons": ["Payment approved by a code alone."]}
    assert client.post("/api/reply", json=facts).json()["by"] == "model"


@pytest.mark.parametrize("path", ["/%00", "/" + "a" * 400])
def test_an_odd_address_is_a_404(path):
    assert client.get(path).status_code == 404


def test_a_dead_model_still_gives_an_answer(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    d = client.post("/api/reply", json=FACTS)
    assert d.status_code == 200 and d.json()["by"] == "rules" and "did not answer" in d.json()["note"]


def test_the_yes_names_the_hours_and_braces_in_a_name_are_harmless():
    d = client.post("/api/reply", json={**FACTS, "deal": "{when} bank", "decision": "in", "when": "6 hours in week 1"}).json()
    assert d["text"].startswith("Yes: {when} bank gets 6 hours in week 1.")


def test_wrong_input_gets_a_sentence():
    assert client.post("/api/reply", json={**FACTS, "decision": "maybe"}).status_code == 422
    assert client.post("/api/reply", content=b"x" * 50_000).status_code == 413
    assert client.get("/api/none").status_code == 404


@pytest.mark.parametrize("path", ["/plan.csv", "/plan.pdf", "/docs/x.png"])
def test_a_missing_file_is_a_404_that_nobody_caches(path):
    r = client.get(path)
    assert r.status_code == 404 and r.headers["cache-control"] == "private, no-store"
