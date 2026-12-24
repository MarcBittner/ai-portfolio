import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from rankdesk import main

client = TestClient(main.app)
ASK = {"wording": "Berberine that reverses insulin resistance", "product": True}


@pytest.fixture
def gateway(monkeypatch):
    seen, answer = [], {"status": 200, "body": {"choices": [{"message": {"content": '"Berberine supports you"'}}]}}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.append((self.path, json.loads(self.rfile.read(int(self.headers["content-length"])))))
            self.send_response(answer["status"])
            self.end_headers()
            body = answer["body"]
            self.wfile.write(body if isinstance(body, bytes) else json.dumps(body).encode())

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setitem(main.used, "calls", 0)
    yield seen, answer
    server.shutdown()
    server.server_close()


def test_without_a_model_it_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").status_code == 200
    assert client.post("/api/reword", json=ASK).json() == {"text": "", "source": "", "reason": "No model is connected"}


def test_passes_the_headline_on_and_names_the_source(gateway):
    seen, _ = gateway
    assert client.post("/api/reword", json=ASK).json() == {
        "text": "Berberine supports you", "source": "language model", "reason": ""}
    path, body = seen[0]
    assert path == "/v1/chat/completions"
    assert body["messages"][1]["content"] == "Product page: Berberine that reverses insulin resistance"


@pytest.mark.parametrize("status,body", [(500, {}), (200, b"not json"), (200, {"choices": []}), (200, []),
                                         (200, {"choices": [{"message": {"content": None}}]}),
                                         (200, {"x_tier": "offline", "choices": []})])
def test_a_broken_model_is_an_answer_not_an_error(gateway, status, body):
    gateway[1].update(status=status, body=body)
    r = client.post("/api/reword", json=ASK)
    assert r.status_code == 200 and r.json()["reason"] == "The model did not answer"


def test_daily_limit_and_bad_input(gateway, monkeypatch):
    monkeypatch.setattr(main, "DAY_CAP", 1)
    assert client.post("/api/reword", json=ASK).json()["text"]
    assert "limit" in client.post("/api/reword", json=ASK).json()["reason"]
    assert len(gateway[0]) == 1
    assert client.post("/api/reword", json={"wording": "x" * 301, "product": True}).status_code == 422
    assert client.post("/api/reword", json={"wording": "", "product": True}).status_code == 422
