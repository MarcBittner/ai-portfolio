import json

from fastapi.testclient import TestClient

from tokenledger.api import app

c = TestClient(app)


def rpc(tok, method, params=None, mid=1):
    h = {"authorization": f"Bearer {tok}"} if tok else {}
    return c.post("/mcp", json={"jsonrpc": "2.0", "id": mid, "method": method, "params": params or {}}, headers=h).json()


def call(tok, name, args):
    r = rpc(tok, "tools/call", {"name": name, "arguments": args})["result"]
    return r["isError"], json.loads(r["content"][0]["text"])


def setup_function():
    c.post("/api/reset")


def test_health_and_page():
    assert c.get("/health").json() == {"status": "ok"}
    assert "MCP" in c.get("/").text


def test_initialize_and_tool_list_depends_on_role():
    assert rpc(None, "initialize")["result"]["serverInfo"]["name"] == "agent-token-spend-chargeback-mcp"
    assert "error" in rpc(None, "tools/list")
    agent = {t["name"] for t in rpc("tok-agent-readonly", "tools/list")["result"]["tools"]}
    fin = {t["name"] for t in rpc("tok-finance", "tools/list")["result"]["tools"]}
    assert "approve_budget_increase" not in agent and "approve_budget_increase" in fin


def test_full_flow_and_tamper_detected():
    err, req = call("tok-risk-lead", "request_budget_increase", {"team": "risk-fraud", "amount": 1000, "reason": "backfill"})
    assert not err
    assert call("tok-finance", "approve_budget_increase", {"request_id": req["id"]})[1]["status"] == "approved"
    assert c.get("/api/audit").json()["verify"]["ok"]
    assert not c.post("/api/audit/tamper").json()["verify"]["ok"]


def test_pii_reason_denied_and_logged():
    args = {"team": "risk-fraud", "amount": 10, "reason": "4111111111111111"}
    err, out = call("tok-risk-lead", "request_budget_increase", args)
    assert err and out["denied_by"] == "pii-filter"
    assert c.get("/api/audit").json()["entries"][-1]["outcome"] == "denied"


def test_unknown_method_and_bad_request():
    assert rpc("tok-finance", "nope")["error"]["code"] == -32601
    assert c.post("/mcp", content=b"{", headers={"content-type": "application/json"}).json()["error"]["code"] == -32700
