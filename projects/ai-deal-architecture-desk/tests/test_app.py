from fastapi.testclient import TestClient

from dealarch import agents, assess, llm, tco
from dealarch.app import app
from dealarch.data import ACCOUNTS

c = TestClient(app)
S = {"x-session": "test-session-1"}


def test_bank_notes_block_on_gap_and_unconfirmed_terms():
    out = c.post("/api/assess", json={"notes": ACCOUNTS["bank"]["notes"]}).json()
    status = {r["key"]: r["status"] for r in out["rows"]}
    assert status["custom_model"] == "gap"
    assert status["training"] == "confirm"
    assert {"residency", "agent_permissions", "human_approval", "audit", "warehouse", "assistants", "crm"} <= set(status)
    assert out["verdict"].startswith("Do not promise yet")
    for r in out["rows"]:
        assert all(q in ACCOUNTS["bank"]["notes"] for q in r["quotes"])


def test_empty_notes():
    assert c.post("/api/assess", json={"notes": ""}).json()["verdict"].startswith("No requirement")


def test_model_proposals_need_known_key_and_verbatim_quote(monkeypatch):
    notes = "CIO: Keep it in Frankfurt.\nIT: We use Okta."
    text = '[{"key":"residency","quote":"Keep it in Frankfurt."},{"key":"residency","quote":"made up"},{"key":"x","quote":"y"},{"key":"audit","quote":"We use Okta."}]'
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(text, "free", "test model"))
    out = assess.model_read(notes)
    assert [r["key"] for r in out["added"]] == ["residency"]
    assert out["rejected"] == 3


def test_model_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert c.post("/api/model-read", json={"notes": "CIO: SSO."}).json()["added"] == []


def test_scopes_region_approval_and_chain():
    c.post("/api/agent/reset", headers=S)

    def call(agent, tool, eu=True):
        return c.post("/api/agent/call", headers=S, json={"agent": agent, "tool": tool, "eu_only": eu}).json()

    assert call("research", "search_calls")["decision"] == "allowed"
    assert call("research", "send_email")["decision"] == "denied"
    assert call("offshore", "search_calls")["decision"] == "denied"
    assert call("offshore", "search_calls", eu=False)["decision"] == "allowed"
    held = call("followup", "send_email")
    assert held["decision"] == "held" and held["result"] is None
    ok = c.post("/api/agent/approve", headers=S, json={"id": held["id"], "approver": "Ada", "ok": True}).json()
    assert ok["decision"] == "approved"
    assert c.post("/api/agent/approve", headers=S, json={"id": held["id"], "approver": "Ada", "ok": True}).status_code == 409
    view = c.get("/api/agent/log", headers=S).json()
    assert view["chain_ok"] and len(view["log"]) == 6
    view["log"][1]["decision"] = "allowed"
    assert not agents.verify(view["log"])


def test_mcp():
    def rpc(method, agent="research", **params):
        return c.post("/mcp", headers={**S, "x-agent": agent}, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})

    assert rpc("initialize").json()["result"]["capabilities"] == {"tools": {}}
    assert [t["name"] for t in rpc("tools/list").json()["result"]["tools"]] == ["search_calls", "get_deal_risks"]
    assert rpc("tools/call", name="send_email").json()["result"]["isError"] is True
    assert rpc("nope").json()["error"]["code"] == -32601
    assert c.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}).status_code == 202


def test_build_or_buy_can_go_both_ways():
    small = tco.compare(tco.Inputs(seats=350))
    assert small["recommend"] == "buy"
    huge = tco.compare(tco.Inputs(seats=20000))
    assert huge["recommend"] == "build"
    assert 350 < small["build_wins_from_seats"] <= 20000


def test_brief_is_private_and_extensionless():
    r = c.post("/api/brief", json={"notes": ACCOUNTS["medtech"]["notes"], "account": "Halden"})
    assert r.headers["cache-control"] == "private, no-store"
    assert "## Risk register" in r.text and "## Validation plan" in r.text


def test_pages():
    assert c.get("/health").json()["ok"]
    assert "AI deal architecture desk" in c.get("/").text
