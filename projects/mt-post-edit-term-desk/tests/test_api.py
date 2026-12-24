import json

import httpx
import pytest
from fastapi.testclient import TestClient

from posteditdesk import main, model

LINE = {"locale": "de-DE", "source": "The safety team", "target": "Das Sicherheitsteam",
        "faults": ["wrong word"], "terms": ["safety = KI-Sicherheit"]}


@pytest.fixture
def client(monkeypatch):
    for name in ("LLM_GATEWAY_URL", "LLM_MODEL", "LLM_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(main, "cap", model.DayCap(100))
    return TestClient(main.app)


def gateway(monkeypatch, handler):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test/")
    real = httpx.AsyncClient
    monkeypatch.setattr(model.httpx, "AsyncClient",
                        lambda **kw: real(transport=httpx.MockTransport(handler), **kw))


def test_health_and_status_without_a_model(client):
    assert client.get("/health").status_code == 200
    assert client.get("/api/status").json() == {"model": False}
    reply = client.post("/api/edit", json=LINE)
    assert (reply.status_code, reply.json()["reason"]) == (424, "no model is connected")


def test_a_model_answer_is_passed_on_with_its_label(client, monkeypatch):
    seen = {}

    def handler(request):
        seen["url"], seen["body"] = str(request.url), json.loads(request.content)
        return httpx.Response(200, json={"model": "m-1", "choices": [{"message": {"content": " Das KI-Sicherheitsteam "}}]})

    gateway(monkeypatch, handler)
    assert client.post("/api/edit", json=LINE).json() == {"text": "Das KI-Sicherheitsteam", "label": "m-1"}
    assert seen["url"] == "http://model.test/v1/chat/completions"
    user = seen["body"]["messages"][1]["content"]
    assert "Das Sicherheitsteam" in user and "safety = KI-Sicherheit" in user and "wrong word" in user


@pytest.mark.parametrize("answer", [
    httpx.Response(500), httpx.Response(200, text="not json"), httpx.Response(200, json={"choices": []}),
    httpx.Response(200, json=[]), httpx.Response(200, json={"choices": [{"message": {"content": None}}]}),
    httpx.Response(200, json={"x_tier": "offline", "choices": [{"message": {"content": "x"}}]}),
])
def test_a_broken_model_is_a_424_with_a_reason(client, monkeypatch, answer):
    gateway(monkeypatch, lambda request: answer)
    reply = client.post("/api/edit", json=LINE)
    assert (reply.status_code, reply.json()["reason"]) == (424, "the model did not answer")


def test_a_dead_address_and_a_malformed_one(client, monkeypatch):
    for url in ("http://127.0.0.1:9", "not a url", "http://"):
        monkeypatch.setenv("LLM_GATEWAY_URL", url)
        assert client.post("/api/edit", json=LINE).status_code == 424


def test_the_day_cap_stops_calls_and_opens_again_the_next_day():
    now = [0.0]
    cap = model.DayCap(2, clock=lambda: now[0])
    assert [cap.take(), cap.take(), cap.take()] == [True, True, False]
    now[0] = 86400.0
    assert cap.take()


def test_wrong_input_is_refused(client):
    assert client.post("/api/edit", json={**LINE, "locale": "xx"}).status_code == 422
    assert client.post("/api/edit", json={**LINE, "source": "a" * 3001}).status_code == 422
