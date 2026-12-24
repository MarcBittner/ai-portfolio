import json

import httpx
import pytest
from fastapi.testclient import TestClient

from promiseplanner import main
from tests.test_reader import NOTE, PIECES

client = TestClient(main.app)
BODY = {"note": NOTE, "pieces": PIECES, "from": "2027-01-04", "customers": []}


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    main.calls.clear()


def gateway(monkeypatch, handler):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    monkeypatch.setattr(main, "transport", httpx.MockTransport(handler))


def reply(content):
    return lambda request: httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


def test_health():
    assert client.get("/health").status_code == 200


def test_without_a_model_the_rules_answer_and_say_so():
    got = client.post("/api/read-note", json=BODY).json()
    assert got["source"] == "rules" and "No language model" in got["why"]
    assert len(got["needs"]) == 4


def test_a_model_answer_is_checked(monkeypatch):
    said = {"customer": "Bramble Pharma", "date": "2027-01-27", "date_quote": "27 January", "worth": 180000, "worth_quote": "$180k a year",
            "signed": False, "needs": [{"piece": "export", "quote": "nightly export"}, {"piece": "alerts", "quote": "alerts on Mars"}]}
    gateway(monkeypatch, reply("```json\n" + json.dumps(said) + "\n```"))
    got = client.post("/api/read-note", json=BODY).json()
    assert got["source"] == "model"
    assert [n["piece"] for n in got["needs"]] == ["export"] and len(got["refused"]) == 1


@pytest.mark.parametrize("handler", [
    reply("I think they want a lot."), reply("[1, 2]"), reply(None), reply('{"needs": []}'),
    lambda r: httpx.Response(500), lambda r: httpx.Response(200, text="<html>"), lambda r: httpx.Response(200, json=[]),
    lambda r: httpx.Response(200, json={"x_tier": "offline", "choices": [{"message": {"content": "{}"}}]}),
])
def test_a_bad_or_missing_model_falls_back_to_the_rules(monkeypatch, handler):
    gateway(monkeypatch, handler)
    r = client.post("/api/read-note", json=BODY)
    assert r.status_code == 200
    assert r.json()["source"] == "rules" and len(r.json()["needs"]) == 4


def test_a_model_that_hangs_falls_back(monkeypatch):
    def hang(request):
        raise httpx.ReadTimeout("slow")
    gateway(monkeypatch, hang)
    assert client.post("/api/read-note", json=BODY).json()["source"] == "rules"


def test_the_model_is_not_called_past_the_hourly_limit(monkeypatch):
    seen = []
    def count(request):
        seen.append(1)
        return httpx.Response(500)
    gateway(monkeypatch, count)
    monkeypatch.setattr(main, "HOURLY_CALLS", 2)
    why = [client.post("/api/read-note", json=BODY).json()["why"] for _ in range(3)]
    assert len(seen) == 2 and "limit" in why[2]


def test_wrong_input_is_named():
    assert client.post("/api/read-note", json={**BODY, "note": "  "}).status_code == 422
    assert client.post("/api/read-note", json={**BODY, "note": "x" * 4001}).status_code == 422
    assert client.post("/api/read-note", json={**BODY, "from": "soon"}).status_code == 422
    assert client.get("/api/nothing").status_code == 404
