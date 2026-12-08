import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from multimodal_ocr import llm


class _Gateway(BaseHTTPRequestHandler):
    tier = "fallback"

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        body = json.dumps(
            {
                "model": "qwen2.5-3b-instruct",
                "choices": [{"message": {"content": "gateway says hi"}}],
                "x_tier": type(self).tier,
                "x_label": "small CPU model",
            }
        ).encode()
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
    url = f"http://127.0.0.1:{srv.server_port}"
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("LLM_MODE", "auto")
    monkeypatch.setenv("LLM_GATEWAY_URL", url)
    monkeypatch.setattr(llm, "ollama_reachable", lambda: False)
    _Gateway.tier = "fallback"
    yield _Gateway
    srv.shutdown()


def test_gateway_answers_ahead_of_offline_and_names_its_tier(gateway):
    req = llm.Request(
        system="sys", messages=[{"role": "user", "content": "hi"}], kind="x", text="hi"
    )
    r = llm.complete(req)
    assert r.provider == "gateway" and r.text == "gateway says hi"
    assert (
        r.model.startswith("fallback: qwen2.5-3b-instruct")
        and "small CPU model" in r.model
    )


def test_gateway_offline_tier_falls_through(gateway):
    gateway.tier = "offline"
    req = llm.Request(
        system="sys", messages=[{"role": "user", "content": "hi"}], kind="x", text="hi"
    )
    assert llm.complete(req).provider == "offline"
