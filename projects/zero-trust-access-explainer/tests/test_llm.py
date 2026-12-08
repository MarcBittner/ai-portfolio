import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from ztaccess import llm

FACTS = {"customer": "Acme", "users": 43, "resources": 8, "reach_before": 344, "reach_after": 124, "reduction_pct": 64,
         "preserved_pct": 100, "unmet": [], "decision": "proceed"}


class _GW(BaseHTTPRequestHandler):
    reply, tier = "Reach drops from 344 to 124 pairs.", "fallback"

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
    _GW.reply, _GW.tier = "Reach drops from 344 to 124 pairs.", "fallback"
    yield _GW
    srv.shutdown()


def test_no_gateway_uses_template(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = llm.explain(FACTS, "security")
    assert out.tier == "offline" and "344" in out.text and out.grounded


def test_grounded_reply_is_shown_with_its_label(gateway):
    out = llm.explain(FACTS, "security")
    assert out.text == gateway.reply and out.tier == "fallback" and out.label == "small CPU model"


def test_invented_number_is_rejected(gateway):
    gateway.reply = "Reach drops by 90 percent."
    out = llm.explain(FACTS, "security")
    assert not out.grounded and "rejected" in out.label and "344" in out.text


def test_offline_tier_uses_template(gateway):
    gateway.tier = "offline"
    assert llm.explain(FACTS, "executive").tier == "offline"


def test_unreachable_gateway(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert "unreachable" in llm.explain(FACTS, "operations").label


def test_audience_changes_prompt_and_template():
    assert llm.system_for("security") != llm.system_for("executive")
    assert llm.template(FACTS, "security") != llm.template(FACTS, "operations")


def test_guided_prompts_are_in_the_gateway_prewarm_file():
    from pathlib import Path

    from ztaccess import api, data, engine

    path = Path(__file__).resolve().parents[2] / "llm-gateway" / "prewarm.jsonl"
    if not path.exists():
        pytest.skip("gateway prewarm file not in this checkout")
    recorded = {json.loads(line)["messages"][-1]["content"] for line in path.read_text().splitlines() if line.strip()}
    for cid, fixes in [("brightloom", []), ("kestrel", []), ("aldermoor", []), ("kestrel", ["dns:dc-east"])]:
        c = data.get(cid, fixes)
        assert llm.prompt_for(api.facts(c, engine.full(c))) in recorded
