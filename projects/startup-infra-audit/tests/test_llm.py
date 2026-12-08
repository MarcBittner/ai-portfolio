import io
import json
import threading
import urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from infraaudit import llm

F = {"title": "Admin or database port open to the internet", "meaning": "reachable", "file": "a.tf",
     "facts": {"port": 22, "cidr": "0.0.0.0/0"}, "fixable": True}


class _GW(BaseHTTPRequestHandler):
    reply, tier = "Port 22 is open to everyone.", "fallback"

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
    _GW.reply, _GW.tier = "Port 22 is open to everyone.", "fallback"
    yield _GW
    srv.shutdown()


def test_no_gateway_uses_template(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = llm.explain(F)
    assert out.tier == "offline" and "port" in out.text


def test_grounded_reply_shown_with_tier(gateway):
    out = llm.explain(F)
    assert out.text == gateway.reply and out.tier == "fallback" and out.grounded


def test_invented_number_rejected(gateway):
    gateway.reply = "Port 22 and 4000 hosts are exposed."
    out = llm.explain(F)
    assert not out.grounded and "rejected" in out.label and "automatic fix" in out.text


def test_offline_tier_uses_template(gateway):
    gateway.tier = "offline"
    assert llm.explain(F).tier == "offline"


def test_unreachable_gateway(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert llm.explain(F).label.startswith("gateway unreachable")


def test_brief_template_and_grounding(gateway):
    top = [{"title": "T", "severity": "critical", "pillar": "security", "file": "a.tf"}]
    gateway.reply = "Fix 1 first."
    assert llm.brief(top).grounded
    gateway.reply = "Fix 9 first."
    assert not llm.brief(top).grounded


def test_busy_gateway_is_retried(monkeypatch, gateway):
    calls = []
    real = llm.urllib.request.urlopen

    def flaky(req, timeout=0):
        calls.append(1)
        if len(calls) == 1:
            raise urllib.error.HTTPError("u", 429, "busy", {}, io.BytesIO(b'{"error": {"retry_after": 0}}'))
        return real(req, timeout=timeout)

    monkeypatch.setattr(llm.urllib.request, "urlopen", flaky)
    assert llm.explain(F).tier == "fallback" and len(calls) == 2
