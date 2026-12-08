import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from rollout_kit import llm, rulegen
from rollout_kit.data import REPOS
from rollout_kit.explain import explain
from rollout_kit.scan import DEFAULT_RULES, scan_repo


class _Gw(BaseHTTPRequestHandler):
    reply = "x"
    tier = "fallback"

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
def gw(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), _Gw)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    yield _Gw
    srv.shutdown()


def _row(name):
    r = REPOS["web-dashboard"]
    return next(x for x in scan_repo("web-dashboard", r["manifest"], r["eco"], DEFAULT_RULES)["rows"]
                if x["name"] == name)


def test_model_text_accepted_with_tier_label(gw):
    gw.reply = "httpclient-js has a critical advisory that is reachable. Upgrade to 0.27.3 or later."
    out = explain(_row("httpclient-js"))
    assert out["tier"] == "fallback" and "reachable" in out["text"] and out["label"]


def test_invented_number_is_rejected(gw):
    gw.reply = "This package has 9999 known exploits and should be removed."
    out = explain(_row("httpclient-js"))
    assert out["tier"] == "offline" and "model reply rejected" in out["label"]


def test_model_rule_valid_json_used(gw):
    gw.reply = ('{"id":"low_dl","action":"warn","when":[{"field":"downloads","op":"<","value":1000}]}')
    d = rulegen.draft("Warn on anything with fewer than 1000 weekly downloads")
    assert d["rule"]["id"] == "low_dl" and d["tier"] == "fallback"


def test_model_rule_invalid_falls_back_to_keywords(gw):
    gw.reply = '{"id":"bad","action":"warn","when":[{"field":"drop_tables","op":"==","value":true}]}'
    d = rulegen.draft("Anything copyleft in a repo we ship to customers needs a ticket.")
    assert d["rule"]["id"] == "copyleft_shipped" and d["tier"] == "offline"


def test_unreachable_gateway_is_labelled(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    out = llm.chat("s", "p", "fallback text")
    assert out["text"] == "fallback text" and "unreachable" in out["label"]
