import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from gpu_incident import drafts
from gpu_incident.analyse import analyse
from gpu_incident.fixtures import build


class Gw(BaseHTTPRequestHandler):
    reply = ""
    tier = "fallback"

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        body = json.dumps({"model": "qwen2.5-3b", "choices": [{"message": {"content": type(self).reply}}],
                           "x_tier": type(self).tier, "x_label": "small CPU model"}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def gw(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), Gw)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    Gw.tier = "fallback"
    yield Gw
    srv.shutdown()


def run(kind="ib_flap"):
    inc = build(kind, 0)
    return inc, analyse(inc)


def test_vendor_ticket_only_for_provider_faults():
    for kind, expect in [("xid79", True), ("ecc", True), ("ib_flap", True), ("thermal", True),
                         ("placement", False), ("env", False), ("healthy", False)]:
        inc, a = run(kind)
        assert (drafts.vendor_ticket(inc, a) is not None) is expect, kind


def test_vendor_ticket_carries_evidence_and_numbers():
    inc, a = run("ib_flap")
    t = drafts.vendor_ticket(inc, a)
    assert "mlx5_2" in t and "link_downed=19" in t and "retry counter exceeded" in t


def test_customer_message_owner_matches_attribution():
    assert "provider's hardware" in drafts.customer_message(*run("xid79"))
    assert "This one is ours" in drafts.customer_message(*run("placement"))
    assert "job's own settings" in drafts.customer_message(*run("env"))
    assert "no fault" in drafts.customer_message(*run("healthy"))


def test_validate_rejects_invented_numbers_and_wrong_owner():
    allowed = "Measured 207.6 GB/s of 360 expected, 42.3 percent below. Owner: provider."
    assert drafts.validate("The provider is fixing it; 207.6 GB/s now.", allowed, "provider") is None
    assert "omits computed figure" in drafts.validate("The provider is fixing it.", allowed, "provider", ("207.6",))
    assert "not in the computed facts" in drafts.validate("The provider will fix it in 4 hours.", allowed, "provider")
    assert "owner" in drafts.validate("It is a fabric issue, 207.6 GB/s.", allowed, "provider")


def test_narrate_without_gateway_is_deterministic(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = drafts.narrate(*run())
    assert r["source"] == "deterministic" and "no model configured" in r["validation"]


def test_narrate_accepts_grounded_model_text(gw):
    gw.reply = "The provider owns this fault on n05: bus bandwidth is 207.6 GB/s, 42.3 percent below the 360 expected."
    r = drafts.narrate(*run())
    assert r["source"] == "model" and r["tier"] == "fallback" and r["label"] == "small CPU model"


def test_narrate_rejects_hallucinated_number(gw):
    gw.reply = "The provider will replace the cable within 48 hours; bandwidth is 207.6 GB/s, 42.3 percent below."
    r = drafts.narrate(*run())
    assert r["source"] == "deterministic" and "48" in r["validation"] and "48 hours" in r["rejected_text"]


def test_narrate_labels_gateway_offline_tier(gw):
    gw.tier = "offline"
    gw.reply = "canned"
    r = drafts.narrate(*run())
    assert r["source"] == "deterministic" and "offline tier" in r["validation"]


def test_alert_rule_is_yaml_shaped():
    assert drafts.alert_rule("gpu_fell_off_bus").startswith("- alert: GpuFellOffBus\n  expr: DCGM_FI_DEV_XID")


def test_gateway_429_is_retried_then_reported_as_busy(monkeypatch):
    import urllib.error

    from gpu_incident import llm

    calls = []

    def boom(req, timeout):
        calls.append(1)
        raise urllib.error.HTTPError("u", 429, "busy", {"Retry-After": "0"}, None)

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setattr(llm.urllib.request, "urlopen", boom)
    a = llm.chat("s", "u")
    assert len(calls) == llm.RETRIES and a.tier == "error" and "busy" in a.label


def test_validate_rejects_swapped_shortfall():
    allowed = "Measured 138.7 GB/s of 360 expected, 61.5 percent below. Owner: provider."
    bad = "The provider owns it: 138.7 GB/s is 360 GB/s below expected."
    assert "shortfall" in drafts.validate(bad, allowed, "provider", ("138.7",), "61.5")
    good = "The provider owns it: 138.7 GB/s, 61.5% below the 360 expected."
    assert drafts.validate(good, allowed, "provider", ("138.7", "61.5"), "61.5") is None
