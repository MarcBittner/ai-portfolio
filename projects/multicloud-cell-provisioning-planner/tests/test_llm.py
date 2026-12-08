import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from cellplan import llm

FACTS = "Customer X. 3 of 6 recorded access samples fail."
TEMPLATE = "3 of 6 samples fail."


class _GW(BaseHTTPRequestHandler):
    reply, tier = "3 of 6 samples fail because of one setting.", "fallback"

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        body = json.dumps({"choices": [{"message": {"content": type(self).reply}}],
                           "x_tier": type(self).tier, "x_label": "small CPU model"}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def gateway(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), _GW)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    _GW.reply, _GW.tier = "3 of 6 samples fail because of one setting.", "fallback"
    yield _GW
    srv.shutdown()


def test_no_gateway_uses_template(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = llm.explain(FACTS, TEMPLATE)
    assert out.tier == "offline" and out.text == TEMPLATE and out.grounded


def test_grounded_reply_is_shown_with_its_label(gateway):
    out = llm.explain(FACTS, TEMPLATE)
    assert out.text.startswith("3 of 6") and out.tier == "fallback" and out.label == "small CPU model"


def test_reply_with_invented_number_is_replaced(gateway):
    gateway.reply = "9 of 6 samples fail."
    out = llm.explain(FACTS, TEMPLATE)
    assert not out.grounded and out.text == TEMPLATE and "rejected" in out.label


def test_offline_tier_and_dead_gateway_fall_back(gateway, monkeypatch):
    gateway.tier = "offline"
    assert llm.explain(FACTS, TEMPLATE).text == TEMPLATE
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    assert "unreachable" in llm.explain(FACTS, TEMPLATE).label


def test_busy_gateway_is_labelled_busy(monkeypatch):
    class Busy(BaseHTTPRequestHandler):
        def do_POST(self):
            self.send_response(503)
            self.end_headers()

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Busy)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    out = llm.explain(FACTS, TEMPLATE)
    srv.shutdown()
    assert out.text == TEMPLATE and "busy or limited (HTTP 503)" in out.label


def test_busy_gateway_is_retried_then_answers(monkeypatch):
    calls = []

    class Flaky(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers.get("content-length", 0)))
            calls.append(1)
            if len(calls) == 1:
                body = json.dumps({"error": {"limit": "busy", "retryable": True, "retry_after": 0}}).encode()
                self.send_response(429)
                self.send_header("retry-after", "0")
            else:
                body = json.dumps({"choices": [{"message": {"content": "3 of 6 samples fail."}}], "x_tier": "fallback", "x_label": "small CPU model"}).encode()
                self.send_response(200)
            self.send_header("content-type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Flaky)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    out = llm.explain(FACTS, TEMPLATE)
    srv.shutdown()
    assert len(calls) == 2 and out.tier == "fallback" and out.text.startswith("3 of 6")
