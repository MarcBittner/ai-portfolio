import httpx
import pytest
from fastapi.testclient import TestClient

from actioncheck import draft, main

client = TestClient(main.app)
BODY = {"source": "public class A {}", "api_version": 66, "failures": ["Someone else's record"], "facts": ["Contact: Name Text"]}


def gateway(handler):
    return httpx.MockTransport(handler)


def test_without_a_model_the_reader_gets_a_reason(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/draft", json=BODY)
    assert r.status_code == 200
    assert r.json() == {"reply": None, "reason": "No model is connected"}


def test_the_prompt_carries_failures_and_facts(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test/")
    seen = {}

    def answer(request: httpx.Request):
        seen["url"], seen["body"] = str(request.url), request.content.decode()
        return httpx.Response(200, json={"choices": [{"message": {"content": "```apex\nx\n```"}}], "model": "m"})

    text, label = draft.ask(draft.prompt(**BODY), gateway(answer))
    assert (text, label) == ("```apex\nx\n```", "m")
    assert seen["url"] == "http://gateway.test/v1/chat/completions"
    assert "Someone else's record" in seen["body"] and "Contact: Name Text" in seen["body"]


def slow(_request):
    raise httpx.ReadTimeout("slow")


@pytest.mark.parametrize(("handler", "reason"), [
    (slow, "too long"),
    (lambda r: httpx.Response(503), "did not answer"),
    (lambda r: httpx.Response(200, text="<html>"), "did not answer"),
    (lambda r: httpx.Response(200, json={"choices": []}), "did not answer"),
    (lambda r: httpx.Response(200, json=[]), "did not answer"),
    (lambda r: httpx.Response(200, json={"choices": [{"message": {"content": None}}]}), "did not answer"),
    (lambda r: httpx.Response(200, json={"choices": [{"message": {"content": "x"}}], "x_tier": "offline"}), "did not answer"),
])
def test_every_model_failure_becomes_a_reason(monkeypatch, handler, reason):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    with pytest.raises(draft.Unavailable, match=reason):
        draft.ask("p", gateway(handler))


def test_a_full_house_does_not_queue(monkeypatch):
    held = [main.slots.acquire(blocking=False) for _ in range(3)]
    try:
        assert "busy" in client.post("/api/draft", json=BODY).json()["reason"]
    finally:
        for _ in held:
            main.slots.release()


def test_limits_on_what_is_sent():
    assert client.post("/api/draft", json={**BODY, "source": "x" * 20_001}).status_code == 422
    assert client.post("/api/draft", content=b"x" * 200_001).status_code == 413
    assert client.get("/health").status_code == 200


def test_a_wrong_address_leads_back_to_the_app():
    r = client.get("/no/such/page")
    assert r.status_code == 404
    assert 'href="/"' in r.text
    assert client.get("/api/none").json() == {"detail": "Not Found"}
