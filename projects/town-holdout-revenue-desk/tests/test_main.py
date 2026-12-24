import asyncio
import importlib
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from townhold import main, reader

ANSWERS = [
    {"id": 0, "text": "Doors open at 7 and I want it packed"},
    {"id": 1, "text": "Phone has been quiet since spring, need it to ring"},
    {"id": 2, "text": "More eyeballs"},
]


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>Desk</title>")
    (tmp_path / "assets" / "a.js").write_text("1")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    reader.calls.clear()
    return TestClient(importlib.reload(main).app)


def gateway(monkeypatch, reply):
    """Puts a stand-in model behind the real HTTP client. `reply` is text, or a function of the request."""
    sent = []

    def handle(request):
        sent.append(json.loads(request.content))
        if callable(reply):
            return reply(request)
        return httpx.Response(200, json={"model": "test-model", "choices": [{"message": {"content": reply}}]})

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test")
    monkeypatch.setattr(reader, "transport", httpx.MockTransport(handle))
    return sent


def read(client, answers=ANSWERS):
    r = client.post("/api/read-answers", json={"answers": answers})
    assert r.status_code == 200
    return r.json()


def test_without_a_model_the_rules_read_and_say_so(client):
    out = read(client)
    assert out["source"] == "rules" and "No model" in out["note"]
    assert {r["id"]: r["job"] for r in out["readings"]} == {0: "date", 1: "steady"}
    assert [x["id"] for x in out["left"]] == [2]


def test_a_model_reading_is_kept_only_with_words_from_the_answer(client, monkeypatch):
    sent = gateway(monkeypatch, json.dumps({"readings": [
        {"id": 0, "job": "date", "words": "doors open at 7"},
        {"id": 1, "job": "steady", "words": "wants more phone calls"},
        {"id": 2, "job": "growth", "words": "eyeballs"},
        {"id": 9, "job": "date", "words": "x"},
    ]}))
    out = read(client)
    assert out["source"] == "model" and out["label"] == "test-model"
    assert out["readings"] == [{"id": 0, "job": "date", "words": "doors open at 7"}]
    assert {x["id"] for x in out["left"]} == {1, 2}
    assert "ledger" not in json.dumps(sent) and len(sent) == 1


def test_model_and_rules_disagreeing_leaves_the_answer_to_a_person(client, monkeypatch):
    gateway(monkeypatch, json.dumps({"readings": [{"id": 1, "job": "news", "words": "since spring"}]}))
    out = read(client)
    assert out["readings"] == []
    assert "disagree" in next(x["why"] for x in out["left"] if x["id"] == 1)


@pytest.mark.parametrize("reply", [
    "I am sorry, I cannot do that.",
    '{"readings": 5}',
    "[]",
    lambda r: httpx.Response(500),
    lambda r: httpx.Response(200, json={"choices": []}),
    lambda r: httpx.Response(200, text="<html>"),
])
def test_a_broken_model_falls_back_to_the_rules(client, monkeypatch, reply):
    gateway(monkeypatch, reply)
    out = read(client)
    assert out["source"] == "rules" and len(out["readings"]) == 2


def test_a_silent_model_falls_back_to_the_rules(client, monkeypatch):
    def silent(request):
        raise httpx.ReadTimeout("slow")

    gateway(monkeypatch, silent)
    assert read(client)["source"] == "rules"


def test_a_model_that_trickles_is_cut_off(client, monkeypatch):
    async def slow(answers):
        await asyncio.sleep(0.5)
        return [{"id": 0, "job": "date", "words": "Doors open"}], "late model"

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test")
    monkeypatch.setattr(reader, "ask", slow)
    monkeypatch.setattr(reader, "TIMEOUT", 0.05)
    assert read(client)["source"] == "rules"


@pytest.mark.parametrize("url", ["http://[bad", "http://host:port", "not an address", "http://127.0.0.1:9"])
def test_a_wrong_model_address_falls_back_to_the_rules(client, monkeypatch, url):
    monkeypatch.setenv("LLM_GATEWAY_URL", url)
    monkeypatch.setattr(reader, "transport", None)
    assert read(client)["source"] == "rules"


def test_a_model_reply_wrapped_in_a_code_fence_is_read(client, monkeypatch):
    gateway(monkeypatch, '```json\n{"readings":[{"id":0,"job":"date","words":"Doors open"}]}\n```')
    assert read(client)["source"] == "model"


def test_too_many_model_calls_use_the_rules(client, monkeypatch):
    sent = gateway(monkeypatch, '{"readings":[{"id":0,"job":"date","words":"Doors open"}]}')
    results = [read(client)["source"] for _ in range(reader.PER_MINUTE + 1)]
    assert results[-1] == "rules" and len(sent) == reader.PER_MINUTE


def test_wrong_input_is_refused(client):
    assert client.post("/api/read-answers", json={"answers": []}).status_code == 422
    assert client.post("/api/read-answers", json={"answers": [{"id": 0, "text": "x" * 301}]}).status_code == 422
    assert client.post("/api/read-answers", json={"answers": [{"id": i, "text": "x"} for i in range(61)]}).status_code == 422
    assert client.post("/api/read-answers", json={"answers": [{"id": 0, "text": "a"}] * 2}).status_code == 422


def test_health_page_and_headers(client):
    assert client.get("/health").json() == {"status": "ok"}
    page = client.get("/")
    assert "connect-src 'self'" in page.headers["content-security-policy"]
    assert page.headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/assets/a.js").headers["cache-control"]
