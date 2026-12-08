import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from helmdebug import llm

FACTS = {"customer": "Acme", "revision": 4, "faults": 3, "patched": 2, "customer_actions": 1, "causes": ["image pull unauthorized"],
         "status": "blocked", "kube": "1.22", "product_cases": 1}


class _GW(BaseHTTPRequestHandler):
    reply, tier = "3 faults found in revision 4.", "fallback"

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
    _GW.reply, _GW.tier = "3 faults found in revision 4.", "fallback"
    yield _GW
    srv.shutdown()


def test_no_gateway_uses_template(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = llm.explain(FACTS, "customer")
    assert out.tier == "offline" and "revision 4" in out.text and out.grounded


def test_grounded_reply_is_shown_with_its_label(gateway):
    out = llm.explain(FACTS, "customer")
    assert out.text == gateway.reply and out.tier == "fallback" and out.label == "small CPU model"


def test_invented_number_is_rejected(gateway):
    gateway.reply = "The release is 90 percent fixed."
    out = llm.explain(FACTS, "customer")
    assert not out.grounded and "rejected" in out.label and "revision 4" in out.text


def test_offline_tier_uses_template(gateway):
    gateway.tier = "offline"
    assert llm.explain(FACTS, "product").tier == "offline"


def test_unreachable_gateway(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert "unreachable" in llm.explain(FACTS, "customer").label


def test_busy_gateway_is_labelled_as_busy(monkeypatch):
    class Busy(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers.get("content-length", 0)))
            self.send_response(429)
            self.end_headers()

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Busy)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    out = llm.explain(FACTS, "customer")
    srv.shutdown()
    assert out.tier == "offline" and "busy" in out.label and out.grounded


def test_audience_changes_prompt_and_template():
    assert llm.system_for("customer") != llm.system_for("product")
    assert llm.template(FACTS, "customer") != llm.template(FACTS, "product")
    assert llm.template({**FACTS, "product_cases": 0}, "product").startswith("Acme: no product change")


def test_guided_prompts_are_in_the_gateway_prewarm_file():
    from pathlib import Path

    from helmdebug import data, engine

    path = Path(__file__).resolve().parents[2] / "llm-gateway" / "prewarm.jsonl"
    if not path.exists():
        pytest.skip("gateway prewarm file not in this checkout")
    recorded = {json.loads(line)["messages"][-1]["content"] for line in path.read_text().splitlines() if line.strip()}
    for cid in data.customers():
        c = data.get(cid)
        f = engine.facts(c, engine.full(c))
        for aud in llm.AUDIENCES:
            assert llm.prompt_for(f, aud) in recorded
