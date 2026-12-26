import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mergedesk import agent
from mergedesk.main import MAX_BODY, create_app

ORDER = {"brief": "Ticket: keep one group.\n--- groups.ts\nexport {}", "files": ["groups.ts"], "checks": False}


@pytest.fixture
def client(tmp_path: Path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<h1>page</h1>")
    for name in ("index-abc.js", "worker-abc.js"):
        (tmp_path / "assets" / name).write_text("1")
    agent.reset()
    return TestClient(create_app(tmp_path))


@pytest.fixture
def gateway(monkeypatch):
    """A real HTTP server in the place of the model."""
    seen, reply = [], {"status": 200, "content": ""}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.append((self.path, dict(self.headers), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            body = json.dumps({"choices": [{"message": {"content": reply["content"]}}]}).encode()
            self.send_response(reply["status"])
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}/v1")
    monkeypatch.setenv("LLM_API_KEY", "k")
    monkeypatch.setenv("LLM_MODEL", "m")
    yield seen, reply
    server.shutdown()


def test_health_and_page(client):
    assert client.get("/health").json() == {"status": "ok"}
    page = client.get("/")
    assert "unsafe-eval" not in page.headers["content-security-policy"]
    assert page.headers["cache-control"] == "no-cache"
    assert client.get("/nowhere").status_code == 404


def test_only_the_worker_may_evaluate_code_and_it_has_no_network(client):
    policy = client.get("/assets/worker-abc.js").headers["content-security-policy"]
    assert policy == "default-src 'none'; script-src 'unsafe-eval'"
    assert "unsafe-eval" not in client.get("/assets/index-abc.js").headers["content-security-policy"]


def test_health_before_the_page_is_built(tmp_path):
    c = TestClient(create_app(tmp_path / "none"))
    assert c.get("/health").status_code == 200
    assert c.get("/").status_code == 404


def test_without_a_model_it_says_so(client, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/agent", json=ORDER)
    assert r.status_code == 200
    assert r.json() == {"source": "none", "why": "No model is connected."}
    assert r.headers["cache-control"] == "private, no-store"


def test_dead_address_is_not_an_error_page(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert client.post("/api/agent", json=ORDER).json() == {"source": "none", "why": "The model did not answer."}


def test_a_good_answer_is_passed_on(client, gateway):
    seen, reply = gateway
    reply["content"] = '```json\n{"files": {"groups.ts": "export const x = 1;"}}\n```'
    r = client.post("/api/agent", json=ORDER)
    assert r.json() == {"source": "model", "files": {"groups.ts": "export const x = 1;"}, "checks": None}
    path, headers, body = seen[0]
    assert path == "/v1/chat/completions" and headers["Authorization"] == "Bearer k" and body["model"] == "m"
    assert ORDER["brief"] in body["messages"][1]["content"]


@pytest.mark.parametrize("content", [
    "I cannot do that.", "[]", '{"files": {}}', '{"files": {"rules.ts": "x"}}', '{"files": {"../../etc/passwd": "x"}}',
    '{"files": {"groups.ts": 5}}', '{"files": {"groups.ts": "x"}, "checks": "check()"}',
    json.dumps({"files": {"groups.ts": "x" * 70_000}}),
])
def test_an_answer_that_breaks_the_limits_is_not_passed_on(client, gateway, content):
    gateway[1]["content"] = content
    r = client.post("/api/agent", json=ORDER).json()
    assert r["source"] == "none" and "could not be used" in r["why"]


def test_new_checks_only_when_they_were_asked_for(client, gateway):
    gateway[1]["content"] = '{"files": {}, "checks": "check()"}'
    assert client.post("/api/agent", json={**ORDER, "checks": True}).json()["checks"] == "check()"


def test_model_error_and_hourly_limit(client, gateway, monkeypatch):
    gateway[1]["status"] = 500
    assert client.post("/api/agent", json=ORDER).json()["why"] == "The model did not answer."
    monkeypatch.setattr(agent, "MAX_CALLS_PER_HOUR", 1)
    assert "this hour" in client.post("/api/agent", json=ORDER).json()["why"]


def test_wrong_input_is_refused_in_words(client):
    for body in ({}, {**ORDER, "brief": ""}, {**ORDER, "files": ["x" * 500]}, []):
        r = client.post("/api/agent", json=body)
        assert r.status_code == 422 and isinstance(r.json()["detail"], str)
    assert client.post("/api/agent", content=b"x" * (MAX_BODY + 1)).status_code == 413
