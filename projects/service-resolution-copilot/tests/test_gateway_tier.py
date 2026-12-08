import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from copilot import llm


class _G(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        body = json.dumps({"choices": [{"message": {"content": "Clean the coil [C-101]."}}], "x_tier": "fallback",
                           "x_label": "small CPU model"}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def gateway(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), _G)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    yield
    srv.shutdown()


def test_offline_label_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = llm.chat("s", "p", "template")
    assert out["tier"] == "offline" and out["text"] == "template"


def test_gateway_tier_is_passed_through(gateway):
    out = llm.chat("s", "p", "template")
    assert out["tier"] == "fallback" and out["label"] == "small CPU model"


def test_unreachable_gateway_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    assert llm.chat("s", "p", "template")["label"].startswith("deterministic template")
