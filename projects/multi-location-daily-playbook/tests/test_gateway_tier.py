import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from playbook import llm


class _Gateway(BaseHTTPRequestHandler):
    tier = "fallback"
    status = 200

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        body = json.dumps({"choices": [{"message": {"content": "gateway says hi"}}], "x_tier": type(self).tier,
                           "x_label": "small CPU model"}).encode()
        self.send_response(type(self).status)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def gateway(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), _Gateway)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    _Gateway.tier, _Gateway.status = "fallback", 200
    yield _Gateway
    srv.shutdown()


def test_no_gateway_is_labelled_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = llm.chat("s", "p", "template")
    assert out["tier"] == "offline" and out["text"] == "template"


def test_fallback_tier_is_labelled(gateway):
    out = llm.chat("s", "p", "template")
    assert out["text"] == "gateway says hi" and out["tier"] == "fallback" and out["label"] == "small CPU model"


def test_rate_limit_uses_template(gateway):
    gateway.status = 429
    out = llm.chat("s", "p", "template")
    assert out["text"] == "template" and "rate limit" in out["label"]


def test_unreachable_uses_template(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    assert llm.chat("s", "p", "template")["text"] == "template"


def test_markdown_heading_and_cut_sentence_are_cleaned(gateway, monkeypatch):
    monkeypatch.setattr(_Gateway, "do_POST", _heading_post)
    out = llm.chat("s", "p", "template")
    assert out["text"] == "First sentence. Second sentence."


def _heading_post(self):
    self.rfile.read(int(self.headers.get("content-length", 0)))
    body = json.dumps({"choices": [{"message": {"content": "### Why\n\nFirst sentence. Second sentence. Third cut off"}},],
                       "x_tier": "fallback"}).encode()
    self.send_response(200)
    self.send_header("content-type", "application/json")
    self.end_headers()
    self.wfile.write(body)


def test_brief_rejects_model_reply_with_invented_number(gateway, monkeypatch):
    from playbook import brief

    monkeypatch.setattr(brief.llm, "chat", lambda *a, **k: {"text": "Campus Commons Cafe expects 999 covers.", "tier": "fallback", "label": "x"})
    out = brief.write("campus")
    assert out["tier"] == "offline" and "rejected" in out["label"] and "468" in out["text"]
