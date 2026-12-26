import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from masterygate import main

client = TestClient(main.app)
BODY = {"task": "question", "lesson": "The moon pulls the sea.", "objective": "Explain tides", "question": "1. Why?"}


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for name in ("LLM_GATEWAY_URL", "LLM_MODEL", "LLM_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    main.recent.clear()


@pytest.fixture
def gateway(monkeypatch):
    """A real server on a real port that answers what the test tells it to."""
    seen, answer = [], {"status": 200, "body": {"choices": [{"message": {"content": "a reply"}}], "model": "stub"}}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            sent = json.loads(self.rfile.read(int(self.headers["content-length"])))
            seen.append((self.path, dict(self.headers), sent))
            raw = answer["body"] if isinstance(answer["body"], bytes) else json.dumps(answer["body"]).encode()
            self.send_response(answer["status"])
            self.send_header("content-length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}")
    yield seen, answer
    server.shutdown()


def reason(**change):
    r = client.post("/api/rewrite", json={**BODY, **change})
    assert r.status_code == 200 and r.json()["text"] is None
    return r.json()["reason"]


def test_health_and_no_model():
    assert client.get("/health").status_code == 200
    assert client.get("/api/model").json() == {"connected": False}
    assert reason() == "no model is connected"


def test_a_reply_is_passed_on_with_its_source(gateway, monkeypatch):
    seen, _ = gateway
    monkeypatch.setenv("LLM_MODEL", "some-model")
    monkeypatch.setenv("LLM_API_KEY", "k")
    assert client.get("/api/model").json() == {"connected": True}
    assert client.post("/api/rewrite", json=BODY).json() == {"text": "a reply", "source": "stub", "reason": None}
    path, headers, sent = seen[0]
    assert path == "/v1/chat/completions" and sent["model"] == "some-model" and headers["authorization"] == "Bearer k"
    assert "The moon pulls the sea." in sent["messages"][1]["content"]


@pytest.mark.parametrize("status,body", [
    (500, {}), (200, b"<html>"), (200, {}), (200, []), (200, {"choices": []}),
    (200, {"choices": [{"message": {"content": None}}]}), (200, {"choices": [{"message": {"content": "x"}}], "x_tier": "offline"}),
])
def test_a_broken_model_gives_a_reason_not_an_error(gateway, status, body):
    gateway[1].update(status=status, body=body)
    assert reason() == "the model did not answer"


@pytest.mark.parametrize("address", ["http://127.0.0.1:9", "not an address", "http://[bad"])
def test_a_dead_address_gives_a_reason(monkeypatch, address):
    monkeypatch.setenv("LLM_GATEWAY_URL", address)
    assert reason() == "the model did not answer"


def test_one_visitor_cannot_use_up_the_model_for_another(gateway):
    a, b = {"x-forwarded-for": "1.1.1.1"}, {"x-forwarded-for": "2.2.2.2"}
    for _ in range(main.CALLS):
        assert client.post("/api/rewrite", json=BODY, headers=a).json()["text"]
    assert "limit" in client.post("/api/rewrite", json=BODY, headers=a).json()["reason"]
    assert client.post("/api/rewrite", json=BODY, headers=b).json()["text"]


def test_bad_requests_are_refused():
    assert client.post("/api/rewrite", json={**BODY, "task": "poem"}).status_code == 422
    assert client.post("/api/rewrite", json={**BODY, "lesson": "x" * 40_001}).status_code == 422
    assert client.post("/api/rewrite", content=b"x" * (main.MAX_BODY + 1)).status_code == 413
    assert client.post("/api/rewrite", content=b"{").status_code == 422
