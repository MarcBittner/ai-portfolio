import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from riskmap import agents, llm
from riskmap.scenarios import SCENARIOS


class _GW(BaseHTTPRequestHandler):
    reply, tier = "", "fallback"

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        body = json.dumps({"choices": [{"message": {"content": type(self).reply}}], "x_tier": type(self).tier, "x_label": "small CPU model"}).encode()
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
    yield _GW
    srv.shutdown()


def facts():
    return llm.summary_facts(agents.review(SCENARIOS["support-triage"].text))


def test_grounded_reply_is_shown(gateway):
    f, t = facts()
    gateway.reply, gateway.tier = "Ten findings, seven of them must be fixed before launch.", "fallback"
    out = llm.explain(f, t)
    assert out.grounded and out.text == gateway.reply and out.tier == "fallback"


def test_reply_with_an_invented_number_is_replaced_by_the_template(gateway):
    f, t = facts()
    gateway.reply = "There are 99 findings."
    out = llm.explain(f, t)
    assert not out.grounded and out.text == t


def test_offline_tier_and_no_gateway_use_the_template(gateway, monkeypatch):
    f, t = facts()
    gateway.reply, gateway.tier = "anything", "offline"
    assert llm.explain(f, t).text == t
    monkeypatch.delenv("LLM_GATEWAY_URL")
    assert llm.explain(f, t).label.startswith("deterministic template")


def test_unreachable_gateway_uses_the_template(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    f, t = facts()
    assert llm.explain(f, t).text == t
