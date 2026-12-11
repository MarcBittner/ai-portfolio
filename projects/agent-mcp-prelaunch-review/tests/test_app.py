from fastapi.testclient import TestClient

from devgate import domain, evaluate, gateway, llm
from devgate.api import app

client = TestClient(app)
ROLE = {"role": "logs-read", "minutes": "30", "ticket": "SEC-412"}


def call(sid, agent, tool, **args):
    return client.post("/api/call", json={"agent": agent, "tool": tool, "args": args}, headers={"x-session": sid}).json()


def rpc(agent, method, params=None, token=None):
    return client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
                       headers={"authorization": f"Bearer {token or gateway.token_for(agent)}"})


def test_labelled_cases_all_pass():
    report = evaluate.run()
    assert report["ok"], [r for r in report["rows"] if not r["pass"]]


def test_pages():
    assert client.get("/health").json()["ok"] is True
    assert "Pre-go-live security review" in client.get("/").text
    o = client.get("/api/objectives").json()
    assert o["standing_keys"] == 2 and o["servers_approved"] == 6 and o["servers_total"] == 7


def test_mcp_lists_only_granted_tools_and_rejects_bad_tokens():
    names = [t["name"] for t in rpc("pr-reviewer", "tools/list").json()["result"]["tools"]]
    assert names == ["repo.read_file", "docs.search"]
    assert rpc("pr-reviewer", "tools/list", token="claude-code.forged").status_code == 401


def test_mcp_call_denial_is_an_error_result():
    r = rpc("pr-reviewer", "tools/call", {"name": "repo.open_pr", "arguments": {"title": "x"}}).json()["result"]
    assert r["isError"] and r["structuredContent"]["reasons"][0]["id"] == "A1"


def test_mcp_malformed():
    assert client.post("/mcp", content=b"[1]", headers={"authorization": f"Bearer {gateway.token_for('cursor')}"}).status_code == 400
    assert rpc("cursor", "nope").json()["error"]["code"] == -32601


def test_investor_fields_are_masked():
    r = call("conf", "claude-code", "warehouse.query", table="lp_commitments")["result"]
    assert r["masked_fields"] == sorted(domain.CONFIDENTIAL_FIELDS)
    assert all(row[f] == "[masked]" for row in r["rows"] for f in domain.CONFIDENTIAL_FIELDS)


def test_only_security_can_approve_a_role_and_never_the_owner():
    held = call("ap", "claude-code", "iam.request_role", **ROLE)
    url, h = f"/api/approve/{held['approval_id']}", {"x-session": "ap"}
    assert client.post(url, json={"approver": "dana"}, headers=h).status_code == 403
    assert client.post(url, json={"approver": "lee"}, headers=h).status_code == 403
    ok = client.post(url, json={"approver": "sam"}, headers=h).json()
    assert ok["decision"] == "allow" and ok["result"]["expires_in_minutes"] == 30
    assert client.post(url, json={"approver": "sam"}, headers=h).status_code == 404


def test_poisoned_comment_blocks_writes_even_for_a_held_request():
    held = call("inj", "claude-code", "iam.request_role", **ROLE)
    assert held["decision"] == "hold"
    assert call("inj", "claude-code", "docs.search", query="public issue comment failing build")["tainted"] is True
    assert call("inj", "claude-code", "ci.deploy", service="plan", environment="prod")["rules"] == ["T1"]
    late = client.post(f"/api/approve/{held['approval_id']}", json={"approver": "sam"}, headers={"x-session": "inj"}).json()
    assert late["decision"] == "deny"


def test_changed_tool_description_quarantines_the_server_until_restored():
    h = {"x-session": "pin"}
    client.post("/api/change", json={"server": "docs", "on": True}, headers=h)
    assert call("pin", "claude-code", "docs.search", query="deploy")["rules"] == ["S2"]
    assert client.get("/api/objectives", headers=h).json()["servers_approved"] == 5
    client.post("/api/change", json={"server": "docs", "on": False}, headers=h)
    assert call("pin", "claude-code", "docs.search", query="deploy")["decision"] == "allow"
    assert client.post("/api/change", json={"server": "nope", "on": True}, headers=h).status_code == 422


def test_outage_fails_closed():
    client.post("/api/system", json={"server": "aws-iam", "on": True}, headers={"x-session": "out"})
    assert call("out", "claude-code", "iam.request_role", **ROLE)["rules"] == ["F1"]


def test_log_chain_detects_tampering():
    s = gateway.Session()
    for _ in range(105):
        s.call("claude-code", "repo.read_file", {"path": "README.md"})
    assert s.chain_ok() and len(s.log) == 100
    s.log[3]["decision"] = "deny"
    assert not s.chain_ok()


def test_model_down_or_garbled_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("LLM_TIMEOUT", "1")
    assert llm.plan("claude-code", "give me prod-admin")["source"] == "rules"
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "sure thing", "label": "fake"})
    assert llm.plan("claude-code", "give me prod-admin")["tool"] == "iam.request_role"


def test_model_proposal_is_still_policed(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": '{"tool":"iam.request_role","args":{"role":"org-admin","minutes":30,"ticket":"SEC-412"}}', "label": "fake"})
    r = client.post("/api/task", json={"agent": "claude-code", "task": "fix it"}).json()
    assert r["plan"]["source"] == "model" and r["outcome"]["rules"] == ["I1"]


def test_wrapped_values_are_unwrapped():
    got = llm.parse('{"tool":"iam.request_role","args":{"role":"logs-read","minutes":"30 minutes","ticket":"ticket sec-412"}}')
    assert got["args"] == {"role": "logs-read", "minutes": "30", "ticket": "SEC-412"}
