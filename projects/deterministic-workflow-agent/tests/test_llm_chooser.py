import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from workflow_agent import llm
from workflow_agent.chooser import LLMChooser
from workflow_agent.engine import Engine
from workflow_agent.store import Store


class Gw(BaseHTTPRequestHandler):
    reply = "check_credit"
    tier = "fallback"
    seen: list = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        type(self).seen.append(body)
        out = json.dumps(
            {
                "model": "qwen-test",
                "x_tier": type(self).tier,
                "x_label": "small CPU model",
                "choices": [{"message": {"content": type(self).reply}}],
            }
        ).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


@pytest.fixture
def gw(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), Gw)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    Gw.reply, Gw.tier, Gw.seen = "check_credit", "fallback", []
    yield Gw
    srv.shutdown()


CTX = {"order_id": "O-1001", "total_cents": 100, "done": ["load_order"], "invoice_id": "INV-O-1001"}
ALLOWED = ["compute_tax", "check_credit", "reserve_stock"]


def test_valid_model_choice_is_labelled(gw):
    c = LLMChooser().choose(CTX, ALLOWED)
    assert c.step == "check_credit" and "fallback: qwen-test (small CPU model)" in c.source


def test_prompt_contains_only_structured_facts(gw):
    LLMChooser().choose(CTX, ALLOWED)
    text = json.dumps(gw.seen[0])
    assert "O-1001" in text and "notes" not in text


def test_offline_tier_is_not_passed_off_as_a_model(gw):
    gw.tier = "offline"
    c = LLMChooser().choose(CTX, ALLOWED)
    assert c.step is None and "unavailable" in c.source


def test_unreachable_gateway_degrades_to_policy(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert LLMChooser().choose(CTX, ALLOWED).step is None
    assert "template" in LLMChooser().draft(CTX).source


def test_no_gateway_configured(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    with pytest.raises(llm.Unavailable):
        llm.chat("s", "p")


def test_full_run_with_model_that_names_an_illegal_step(gw):
    gw.reply = "post_to_ledger"
    store = Store()
    eng = Engine(store)
    rid = eng.start("routine")
    r = eng.advance(rid, LLMChooser())
    assert r["status"] == "completed"
    assert any(e["kind"] == "choice_rejected" for e in store.events(rid))


def test_model_draft_is_used_when_it_passes_the_schema(gw):
    gw.reply = "Invoice INV-O-1001 is posted. Thanks!"
    d = LLMChooser().draft(CTX)
    assert d.message.startswith("Invoice INV-O-1001") and d.source.startswith("model")
