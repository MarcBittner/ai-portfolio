import json

from fastapi.testclient import TestClient

from awstriage import drafts, llm, mcp
from awstriage.agent import investigate
from awstriage.api import app
from awstriage.fixtures import build

c = TestClient(app)


def rpc(method, params=None, rid=1):
    return c.post("/mcp", json={"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}})


def test_mcp_lists_only_read_tools_and_calls_them():
    names = {t["name"] for t in rpc("tools/list").json()["result"]["tools"]}
    assert {"check_mtu", "check_dns", "get_evidence", "lookup_control"} <= names
    assert not any(n.startswith(("apply", "approve", "propose")) for n in names)
    r = rpc("tools/call", {"name": "check_mtu", "arguments": {"incident": "vpn_mtu-0"}}).json()["result"]
    assert r["isError"] is False and json.loads(r["content"][0]["text"])["supported"] is True


def test_mcp_errors_and_notifications():
    assert rpc("tools/call", {"name": "approve", "arguments": {}}).json()["result"]["isError"] is True
    assert rpc("nope").json()["error"]["code"] == -32601
    assert c.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}).status_code == 202
    assert rpc("initialize").json()["result"]["serverInfo"]["name"] == "aws-connection-triage"
    assert mcp.handle({"id": 3, "method": "ping"})["result"] == {}


def test_validate_rejects_invented_numbers_and_missing_resource():
    allowed = "resource BankVpn tunnel MTU is 1400 segments 1448"
    assert drafts.validate("BankVpn fails at MTU 1400.", allowed, ("BankVpn",)) is None
    assert "not in the computed facts" in drafts.validate("BankVpn fails at MTU 1500.", allowed, ("BankVpn",))
    assert "omits" in drafts.validate("The VPN fails.", allowed, ("BankVpn",))
    assert drafts.validate("  ", allowed, ()) == "empty answer"


def fake(text, tier="fallback", error=""):
    return lambda *a, **k: llm.Answer(text, tier, "small model", "qwen", 5.0, error)


def test_narrate_uses_model_text_only_when_it_passes(monkeypatch):
    inc = build("vpn_mtu", 0)
    a = investigate(inc)
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm, "chat", fake("BankVpn drops large segments over the tunnel; the partner owns the ICMP filter."))
    ok = drafts.narrate(inc, a)
    assert ok["source"] == "model" and ok["tier"] == "fallback"
    monkeypatch.setattr(llm, "chat", fake("BankVpn drops 99999 segments."))
    bad = drafts.narrate(inc, a)
    assert bad["source"] == "deterministic" and "rejected" in bad["validation"] and bad["rejected_text"]
    monkeypatch.setattr(llm, "chat", fake("anything", tier="offline"))
    assert "offline tier" in drafts.narrate(inc, a)["validation"]
    monkeypatch.setattr(llm, "chat", fake("", tier="error", error="gateway unreachable"))
    assert "unavailable" in drafts.narrate(inc, a)["validation"]


def test_narrate_without_gateway_is_deterministic(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = drafts.narrate(build("healthy", 0), investigate(build("healthy", 0)))
    assert r["source"] == "deterministic" and "no fault" in r["text"].lower()
