"""Shared-gateway provider: answers ahead of the mock and labels the tier."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from persona_twin.config import Settings
from persona_twin.llm import LLMRequest, get_router


def _serve(reply: dict):
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers.get("content-length", 0)))
            body = json.dumps(reply).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


@pytest.fixture
def gateway():
    servers = []

    def make(reply):
        s = _serve(reply)
        servers.append(s)
        return f"http://127.0.0.1:{s.server_port}"

    yield make
    for s in servers:
        s.shutdown()


REQ = LLMRequest(system="s", user="u")


def test_backend_only_when_url_set():
    assert "gateway" not in Settings(_env_file=None).llm_backends
    s = Settings(_env_file=None, gateway_url="http://x")
    assert s.llm_backends[-2:] == ["gateway", "mock"]


async def test_gateway_answers_and_labels_fallback_tier(gateway):
    url = gateway(
        {
            "choices": [{"message": {"content": "hello"}}],
            "model": "qwen2.5-3b-instruct",
            "x_tier": "fallback",
            "x_label": "small CPU model",
        }
    )
    router = get_router(Settings(_env_file=None, gateway_url=url))
    resp, decision = await router.complete(REQ)
    assert resp.text == "hello"
    assert resp.provider == "gateway"
    assert resp.model == "fallback: qwen2.5-3b-instruct (small CPU model)"
    assert decision.provider == "gateway"


async def test_offline_tier_falls_through_to_mock(gateway):
    url = gateway(
        {"choices": [{"message": {"content": "x"}}], "x_tier": "offline", "model": "m"}
    )
    router = get_router(Settings(_env_file=None, gateway_url=url))
    resp, decision = await router.complete(REQ)
    assert resp.provider == "mock"
    assert decision.fallbacks
