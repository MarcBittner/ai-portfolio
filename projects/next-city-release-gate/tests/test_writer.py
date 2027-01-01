"""The model's wording is used only when the check passes; any failure falls back and says so."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

from citygate.api import create_app

QUESTION = {"as_city": "quillmoor", "question": "What is the front setback in district R-1?"}
GOOD = {"answer": "It is 30 feet.", "quote": "In district R-1 the front setback is at least 30 feet."}


@pytest.fixture
def gateway(monkeypatch):
    reply = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            body = json.dumps({"choices": [{"message": {"content": reply["content"]}}]}).encode()
            self.send_response(reply.get("status", 200))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}/v1")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    yield reply
    server.shutdown()


@pytest.mark.parametrize(
    "content, status, writer",
    [
        (json.dumps(GOOD), 200, "model"),
        (json.dumps({**GOOD, "answer": "It is 99 feet."}), 200, "recorded"),
        (json.dumps({**GOOD, "quote": "Houses sit wherever they like."}), 200, "recorded"),
        ("not json", 200, "recorded"),
        (json.dumps(GOOD), 500, "recorded"),
    ],
)
def test_who_words_the_answer(gateway, content, status, writer):
    gateway.update(content=content, status=status)
    with TestClient(create_app()) as client:
        result = client.post("/api/ask", json=QUESTION).json()
    assert result["writer"] == writer and "99" not in result["answer"] and result["problems"] == []
