import asyncio

import httpx
import pytest
from fastapi.testclient import TestClient

from preflight import main


@pytest.fixture
def client(monkeypatch, tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<h1>app</h1>")
    (tmp_path / "assets" / "run.worker-abc.js").write_text("1")
    (tmp_path / "assets" / "index-abc.js").write_text("1")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(main.create_app())


def gateway(monkeypatch, handler):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test/")
    real = httpx.AsyncClient
    monkeypatch.setattr(
        main.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw)
    )


def test_without_a_gateway_it_says_so(client):
    r = client.post("/api/draft", json={"prompt": "Write"})
    assert r.status_code == 200
    assert r.json() == {"text": "", "label": "", "reason": "no model is connected"}


def test_a_reply_is_passed_on_with_its_label(client, monkeypatch):
    seen = {}

    def answer(request):
        seen["url"] = str(request.url)
        seen["body"] = request.content.decode()
        return httpx.Response(200, json={"choices": [{"message": {"content": " Hi "}}], "model": "m1"})

    gateway(monkeypatch, answer)
    assert client.post("/api/draft", json={"prompt": "Write"}).json()["text"] == "Hi"
    assert seen["url"] == "http://gateway.test/v1/chat/completions"
    assert "Write" in seen["body"]


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        (httpx.Response(500), "error 500"),
        (httpx.Response(429), "used up"),
        (httpx.Response(200, text="<html>"), "could not be read"),
        (httpx.Response(200, json={"choices": []}), "could not be read"),
        (httpx.Response(200, json={"choices": [{"message": {"content": None}}]}), "could not be read"),
        (httpx.Response(200, json=["x"]), "could not be read"),
        (httpx.ReadTimeout("slow"), "in time"),
        (httpx.ConnectError("down"), "could not be reached"),
    ],
)
def test_a_broken_gateway_is_a_424_with_a_reason(client, monkeypatch, answer, reason):
    def reply(_request):
        if isinstance(answer, Exception):
            raise answer
        return answer

    gateway(monkeypatch, reply)
    r = client.post("/api/draft", json={"prompt": "Write"})
    assert r.status_code == 424
    assert reason in r.json()["reason"]


def test_an_offline_gateway_tier_counts_as_no_model(client, monkeypatch):
    body = {"x_tier": "offline", "choices": [{"message": {"content": "canned"}}]}
    gateway(monkeypatch, lambda _r: httpx.Response(200, json=body))
    assert client.post("/api/draft", json={"prompt": "Write"}).status_code == 424


def test_prompts_are_limited(client):
    assert client.post("/api/draft", json={"prompt": "x" * 8001}).status_code == 422
    assert client.post("/api/draft", json={"prompt": ""}).status_code == 422


def test_only_the_test_runner_may_evaluate_code_and_it_has_no_network(client):
    page = client.get("/").headers["content-security-policy"]
    runner = client.get("/assets/run.worker-abc.js").headers["content-security-policy"]
    assert "unsafe-eval" not in page
    assert "'unsafe-eval'" in runner
    assert "connect-src 'none'" in runner
    assert "unsafe-eval" not in client.get("/assets/index-abc.js").headers["content-security-policy"]


def test_health_and_unknown_pages(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/nope").status_code == 404


@pytest.mark.parametrize("url", ["nonsense", "http://host:port", "http://[bad"])
def test_an_address_that_is_not_one_is_a_424(client, monkeypatch, url):
    monkeypatch.setenv("LLM_GATEWAY_URL", url)
    r = client.post("/api/draft", json={"prompt": "Write"})
    assert r.status_code == 424
    assert "could not be reached" in r.json()["reason"]


def test_a_visitor_does_not_queue_for_ever_behind_slow_answers(client, monkeypatch):
    async def slow(_url, _prompt):
        await asyncio.sleep(1.5)
        return "Hi", "m"

    monkeypatch.setattr(main, "ask_model", slow)
    monkeypatch.setattr(main, "QUEUE_SECONDS", 0.2, raising=False)
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")

    async def visitors():
        transport = httpx.ASGITransport(app=main.create_app())
        async with httpx.AsyncClient(transport=transport, base_url="http://app") as http:
            return await asyncio.gather(*(http.post("/api/draft", json={"prompt": "x"}) for _ in range(6)))

    replies = asyncio.run(visitors())
    assert sorted(r.status_code for r in replies) == [200] * 4 + [424] * 2
    assert "busy" in replies[-1].json()["reason"]


def test_the_test_runner_is_kept_by_the_browser_so_a_sleeping_server_does_not_stop_a_run(client):
    assert "immutable" in client.get("/assets/run.worker-abc.js").headers["cache-control"]
    assert "cache-control" not in client.get("/assets/gone.js").headers
    assert client.get("/").headers["cache-control"] == "no-cache"
