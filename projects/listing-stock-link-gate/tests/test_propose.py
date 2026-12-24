import json

import httpx
import pytest
from fastapi.testclient import TestClient

from linkgate import main
from linkgate.propose import NoProposal, read

SKUS = [{"id": "CHOC", "name": "Oat Bar Chocolate", "grams": 45}, {"id": "BERRY", "name": "Oat Bar Berry"}]
BODY = {"title": "Oat Bar Chocolate, two boxes of six", "grams": 577, "skus": SKUS}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    with TestClient(main.app) as c:
        yield c


def model(client, monkeypatch, answer):
    """Connect a gateway that gives this answer; returns the requests it saw."""
    seen = []

    def handle(request):
        seen.append(request)
        return answer(request) if callable(answer) else httpx.Response(
            200, json={"choices": [{"message": {"content": answer}}], "model": "test-model"})
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test/")
    main.app.state.client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    return seen


def test_a_good_answer_comes_back_with_its_source(client, monkeypatch):
    seen = model(client, monkeypatch, 'Sure: {"link": [{"sku": "CHOC", "units": 12}]}')
    assert client.post("/api/propose", json=BODY).json() == {"link": {"CHOC": 12}, "source": "test-model"}
    assert str(seen[0].url) == "http://gateway.test/v1/chat/completions"
    assert "577 g" in json.loads(seen[0].content)["messages"][1]["content"]


@pytest.mark.parametrize("text, reason", [
    ('{"link": [{"sku": "GOLD", "units": 1}]}', "not in the catalog"),
    ('{"link": [{"sku": "CHOC", "units": 1}, {"sku": "GOLD", "units": 1}]}', "not in the catalog"),
    ('{"link": [{"sku": "CHOC", "units": 0}]}', "cannot be right"),
    ('{"link": [{"sku": "CHOC", "units": 1.5}]}', "cannot be right"),
    ('{"link": [{"sku": "CHOC", "units": true}]}', "cannot be right"),
    ('{"link": [{"sku": "CHOC", "units": 5000}]}', "cannot be right"),
    ('{"link": []}', "could not tell"),
    ('{"link": null}', "could not be read"),
    ('{"link": [{"sku": ["CHOC"], "units": 1}]}', "could not be read"),
    ("[1]", "could not be read"),
    ("I think it is chocolate", "could not be read"),
    ("{broken", "could not be read"),
])
def test_an_answer_code_does_not_trust_is_dropped_whole(text, reason):
    with pytest.raises(NoProposal, match=reason):
        read(text, {"CHOC", "BERRY"})


def fail(_):
    raise httpx.ConnectTimeout("gone")


@pytest.mark.parametrize("answer, reason", [
    (fail, "did not answer"),
    (lambda _: httpx.Response(500), "did not answer"),
    (lambda _: httpx.Response(200, text="<html>"), "did not answer"),
    (lambda _: httpx.Response(200, json=[]), "did not answer"),
    (lambda _: httpx.Response(200, json={"x_tier": "offline"}), "No model is available"),
])
def test_a_model_that_is_down_is_a_reason_not_an_error(client, monkeypatch, answer, reason):
    model(client, monkeypatch, answer)
    r = client.post("/api/propose", json=BODY)
    assert r.status_code == 200
    assert r.json()["link"] is None
    assert reason in r.json()["reason"]


def test_without_a_gateway_it_says_so(client):
    assert client.post("/api/propose", json=BODY).json() == {"link": None, "reason": "No model is connected."}


def test_calls_are_capped(client, monkeypatch):
    seen = model(client, monkeypatch, '{"link": [{"sku": "CHOC", "units": 12}]}')
    monkeypatch.setattr(main, "CALLS_PER_HOUR", 2)
    answers = [client.post("/api/propose", json=BODY).json() for _ in range(3)]
    assert len(seen) == 2
    assert "for this hour" in answers[2]["reason"]


@pytest.mark.parametrize("body", [{}, {**BODY, "title": ""}, {**BODY, "title": "x" * 161}, {**BODY, "skus": []}])
def test_a_bad_request_is_422_with_a_sentence(client, body):
    r = client.post("/api/propose", json=body)
    assert r.status_code == 422
    assert "not complete" in r.json()["error"]


def test_health(client):
    assert client.get("/health").status_code == 200


def test_a_huge_request_is_refused_before_it_is_read(client):
    r = client.post("/api/propose", content=b"a" * 70_000)
    assert r.status_code == 413
    assert "too large" in r.json()["error"]
    assert client.post("/api/propose", content=iter([b"{}"])).status_code == 411


def test_broken_json_gets_a_sentence_without_a_position(client):
    r = client.post("/api/propose", content=b"{x", headers={"Content-Type": "application/json"})
    assert r.json()["error"] == "The request is not complete: check body."


def test_an_unknown_address_leads_back_to_the_page(client):
    r = client.get("/nope")
    assert r.status_code == 404
    assert '<a href="/">' in r.text
