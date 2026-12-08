import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from ragbench import llm


class _Gateway(BaseHTTPRequestHandler):
    tier = "fallback"

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        body = json.dumps({
            "model": "qwen2.5-3b-instruct",
            "choices": [{"message": {"content": "gateway says hi"}}],
            "x_tier": type(self).tier, "x_label": "small CPU model",
        }).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def gateway(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), _Gateway)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.setattr(llm, k, None)
    monkeypatch.setattr(llm, "LLM_MODE", "auto")
    monkeypatch.setattr(llm, "LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    monkeypatch.setattr(llm, "_ollama", lambda *a: (_ for _ in ()).throw(OSError("down")))
    _Gateway.tier = "fallback"
    yield _Gateway
    srv.shutdown()


def test_gateway_answers_ahead_of_offline_and_names_its_tier(gateway):
    r = llm.complete("hi")
    assert r.provider == "gateway" and r.text == "gateway says hi"
    assert r.model.startswith("fallback: qwen2.5-3b-instruct")
    assert "small CPU model" in r.model


def test_gateway_offline_tier_falls_through(gateway):
    gateway.tier = "offline"
    assert llm.complete("hi").provider == "mock"
