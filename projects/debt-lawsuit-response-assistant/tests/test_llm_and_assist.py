import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from suitresponse import assist, llm
from suitresponse.extract import extract


class Gateway(BaseHTTPRequestHandler):
    tier, content, code = "fallback", "hello", 200

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        body = json.dumps({"model": "qwen", "choices": [{"message": {"content": type(self).content}}],
                           "x_tier": type(self).tier, "x_label": "small CPU model"}).encode()  # fmt: skip
        self.send_response(type(self).code)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def gateway(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), Gateway)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    Gateway.tier, Gateway.content, Gateway.code = "fallback", "hello", 200
    yield Gateway
    srv.shutdown()


def test_no_gateway_is_labelled_offline():
    r = llm.complete("s", "p")
    assert not r.answered and r.tier == "offline"


def test_fallback_tier_is_labelled(gateway):
    r = llm.complete("s", "p")
    assert r.answered and r.tier == "fallback" and r.label == "small CPU model" and r.text == "hello"


def test_gateway_offline_tier_is_not_an_answer(gateway):
    gateway.tier = "offline"
    assert not llm.complete("s", "p").answered


def test_rate_limit_is_labelled(gateway):
    gateway.code = 429
    assert llm.complete("s", "p").tier == "rate_limited"


def test_unreachable_gateway_does_not_raise(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert llm.complete("s", "p", timeout=2).tier == "unreachable"


def test_assist_accepts_only_grounded_values(gateway, messy):
    gateway.content = '{"amount": 2762.40, "served_date": "2026-12-03"}'
    fields, log = assist.run(messy, extract(messy))
    by = {p["field"]: p for p in log["proposals"]}
    assert not by["amount"]["accepted"] and "does not appear" in by["amount"]["why"]
    assert by["served_date"]["accepted"]
    assert fields["amount"].method == "heuristic" and fields["served_date"].method == "llm"
    assert fields["served_date"].confidence < 0.8


def test_assist_accepts_a_figure_that_is_in_the_text(gateway, messy):
    gateway.content = 'Sure: {"amount": "812.40"}'
    fields, _ = assist.run(messy, extract(messy))
    assert fields["amount"].value == "812.40" and fields["amount"].method == "llm"


def test_assist_skips_the_model_when_nothing_is_uncertain(gateway, clean):
    _, log = assist.run(clean, extract(clean))
    assert log["asked"] == [] and log["model"] is None
