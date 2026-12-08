import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from attack_surface import llm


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
    monkeypatch.setattr(llm, "_ollama_reachable", lambda: False)
    _Gateway.tier = "fallback"
    yield _Gateway
    srv.shutdown()


def _off(system, user):
    return "deterministic"


def test_gateway_answers_ahead_of_offline_and_names_its_tier(gateway):
    r = llm.complete("sys", "hi", offline=_off)
    assert r.provider == "gateway"
    assert r.text == "gateway says hi"
    assert (
        r.model.startswith("fallback: qwen2.5-3b-instruct")
        and "small CPU model" in r.model
    )


def test_gateway_offline_tier_falls_through_to_deterministic(gateway):
    gateway.tier = "offline"
    r = llm.complete("sys", "hi", offline=_off)
    assert r.provider == "offline" and r.text == "deterministic"


def test_no_gateway_url_keeps_old_chain(gateway, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL")
    assert llm.complete("sys", "hi", offline=_off).provider == "offline"
