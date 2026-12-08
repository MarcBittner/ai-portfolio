import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from ciengage import llm

FACTS = {"customer": "Acme", "decision": "proceed", "open": [], "routed": [], "product_gaps": 1, "change_requests": 2, "hours": 96, "weeks": 4,
         "p95_before": 66, "p95_after": 24, "wait_after": 85, "cost_before": 3917, "cost_after": 682}


class _GW(BaseHTTPRequestHandler):
    reply, tier = "About 96 hours take p95 from 66 to 24 minutes.", "fallback"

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
    _GW.reply, _GW.tier = "About 96 hours take p95 from 66 to 24 minutes.", "fallback"
    yield _GW
    srv.shutdown()


def test_no_gateway_uses_template(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = llm.explain(FACTS, "executive")
    assert out.tier == "offline" and "96 hours" in out.text and out.grounded


def test_grounded_reply_is_shown_with_its_label(gateway):
    out = llm.explain(FACTS, "executive")
    assert out.text == gateway.reply and out.tier == "fallback" and out.label == "small CPU model"


def test_invented_number_is_rejected(gateway):
    gateway.reply = "Build time drops by 90 percent."
    out = llm.explain(FACTS, "executive")
    assert not out.grounded and "rejected" in out.label and "96 hours" in out.text


def test_offline_tier_uses_template(gateway):
    gateway.tier = "offline"
    assert llm.explain(FACTS, "platform").tier == "offline"


def test_unreachable_gateway(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert "unreachable" in llm.explain(FACTS, "handoff").label


def test_rate_limited_gateway_is_labelled_busy(gateway, monkeypatch):
    import urllib.error

    def busy(*a, **k):
        raise urllib.error.HTTPError("u", 429, "Too Many Requests", {}, None)

    monkeypatch.setattr(llm, "_gateway", busy)
    out = llm.explain(FACTS, "executive")
    assert out.tier == "offline" and "rate limited" in out.label and "96 hours" in out.text


def test_audience_changes_prompt_and_template():
    assert llm.system_for("platform") != llm.system_for("executive")
    assert llm.template(FACTS, "platform") != llm.template(FACTS, "handoff")


def test_guided_prompts_are_in_the_gateway_prewarm_file():
    from pathlib import Path

    from ciengage import api, data, engine

    path = Path(__file__).resolve().parents[2] / "llm-gateway" / "prewarm.jsonl"
    if not path.exists():
        pytest.skip("gateway prewarm file not in this checkout")
    recorded = {tuple(m["content"] for m in json.loads(line)["messages"]) for line in path.read_text().splitlines() if line.strip()}
    for aud in llm.AUDIENCES:
        for cid, fixes in [("orchard", []), ("tessera", []), ("quarry", []), ("tessera", ["tool:build:docker"])]:
            c = data.get(cid, fixes)
            assert (llm.system_for(aud), llm.prompt_for(api.facts(c, engine.full(c)))) in recorded
