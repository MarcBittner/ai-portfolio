import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from stackdoctor import llm

FACTS = {"scenario": "Acme", "findings": 3, "high": 2, "causes": ["QUEUE_KEYS_LOST"], "unconfirmed": [], "patch_status": "ready",
         "running": 6, "needed_now": 13, "needed_10x": 124, "cost_10x": 5369}


class _GW(BaseHTTPRequestHandler):
    reply, tier = "3 findings, 2 serious.", "fallback"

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
    _GW.reply, _GW.tier = "3 findings, 2 serious.", "fallback"
    yield _GW
    srv.shutdown()


def test_no_gateway_uses_template(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = llm.explain(FACTS, "user")
    assert out.tier == "offline" and "3 configuration finding" in out.text and out.grounded


def test_grounded_reply_is_shown_with_its_label(gateway):
    out = llm.explain(FACTS, "user")
    assert out.text == gateway.reply and out.tier == "fallback" and out.label == "small CPU model"


def test_invented_number_is_rejected(gateway):
    gateway.reply = "The stack is 90 percent fixed."
    out = llm.explain(FACTS, "user")
    assert not out.grounded and "rejected" in out.label and "3 configuration finding" in out.text


def test_offline_tier_uses_template(gateway):
    gateway.tier = "offline"
    assert llm.explain(FACTS, "oncall").tier == "offline"


def test_unreachable_gateway(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert "unreachable" in llm.explain(FACTS, "user").label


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
    out = llm.explain(FACTS, "user")
    srv.shutdown()
    assert out.tier == "offline" and "busy" in out.label and out.grounded


def test_audience_changes_prompt_and_template():
    assert llm.system_for("user") != llm.system_for("oncall")
    assert llm.template(FACTS, "user") != llm.template(FACTS, "oncall")
    assert "13 needed" in llm.template(FACTS, "oncall")


def test_guided_prompts_are_in_the_gateway_prewarm_file():
    from pathlib import Path

    from stackdoctor import data, engine

    path = Path(__file__).resolve().parents[2] / "llm-gateway" / "prewarm.jsonl"
    if not path.exists():
        pytest.skip("gateway prewarm file not in this checkout")
    recorded = {json.loads(line)["messages"][-1]["content"] for line in path.read_text().splitlines() if line.strip()}
    for sid, c in data.scenarios().items():
        f = engine.facts(c, engine.run(c))
        for aud in llm.AUDIENCES:
            assert llm.prompt_for(f, aud) in recorded, (sid, aud)
