from fastapi.testclient import TestClient

from sitegw import evaluate, gateway, llm
from sitegw.api import app

client = TestClient(app)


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
    assert "MCP gateway" in client.get("/").text
    assert client.get("/api/meta").json()["coverage"]["next"] == "visitor-kiosk script"


def test_mcp_lists_only_granted_tools_and_rejects_bad_tokens():
    names = [t["name"] for t in rpc("facilities-helper", "tools/list").json()["result"]["tools"]]
    assert names == ["docs.search"]
    assert rpc("facilities-helper", "tools/list", token="alarm-triage.forged").status_code == 401
    own = gateway.token_for("facilities-helper").split(".")[1]
    assert rpc("x", "tools/list", token=f"alarm-triage.{own}").status_code == 401


def test_mcp_call_denial_is_an_error_result():
    r = rpc("facilities-helper", "tools/call", {"name": "pacs.unlock_door", "arguments": {"site": "south-1", "door": "D-DOCK"}}).json()["result"]
    assert r["isError"] and r["structuredContent"]["reasons"][0]["id"] == "A1"


def test_mcp_malformed():
    assert client.post("/mcp", content=b"[1]", headers={"authorization": f"Bearer {gateway.token_for('onboarding')}"}).status_code == 400
    assert rpc("onboarding", "nope").json()["error"]["code"] == -32601


def test_pii_is_masked():
    rows = call("pii", "alarm-triage", "pacs.list_door_events", site="west-1")["result"]["events"]
    assert all(r["person"] == "[redacted]" for r in rows)


def test_retrieval_filters_by_team_before_ranking():
    docs = call("rag", "facilities-helper", "docs.search", site="south-1", query="installer badge dock")["result"]["documents"]
    assert [d["id"] for d in docs] == ["RB-12"]


def test_approval_rules():
    held = call("ap", "alarm-triage", "pacs.unlock_door", site="west-1", door="D-SERVER")
    url, h = f"/api/approve/{held['approval_id']}", {"x-session": "ap"}
    assert client.post(url, json={"approver": "dana"}, headers=h).status_code == 403
    assert client.post(url, json={"approver": "lee"}, headers=h).status_code == 403
    assert client.post(url, json={"approver": "sam"}, headers=h).json()["decision"] == "allow"
    assert client.post(url, json={"approver": "sam"}, headers=h).status_code == 404


def test_poisoned_document_blocks_writes_even_for_a_held_request():
    held = call("inj", "alarm-triage", "pacs.unlock_door", site="west-1", door="D-SERVER")
    assert held["decision"] == "hold"
    assert call("inj", "alarm-triage", "docs.search", site="west-1", query="installer note reader")["tainted"] is True
    assert call("inj", "alarm-triage", "pacs.unlock_door", site="west-1", door="D-SERVER")["rules"] == ["T1"]
    late = client.post(f"/api/approve/{held['approval_id']}", json={"approver": "sam"}, headers={"x-session": "inj"}).json()
    assert late["decision"] == "deny"


def test_outage_fails_closed_for_writes_and_marks_reads_stale():
    client.post("/api/system", json={"system": "pacs", "down": True}, headers={"x-session": "out"})
    assert call("out", "alarm-triage", "pacs.unlock_door", site="west-1", door="D-SERVER")["rules"] == ["F1"]
    assert call("out", "alarm-triage", "pacs.list_door_events", site="west-1")["result"]["stale"] is True


def test_log_chain_detects_tampering():
    s = gateway.Session()
    for _ in range(105):
        s.call("alarm-triage", "pacs.list_door_events", {"site": "west-1"})
    assert s.chain_ok() and len(s.log) == 100
    s.log[3]["decision"] = "deny"
    assert not s.chain_ok()


def test_model_down_or_garbled_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("LLM_TIMEOUT", "1")
    assert llm.plan("alarm-triage", "unlock the server room")["source"] == "rules"
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "sure thing", "label": "fake"})
    assert llm.plan("alarm-triage", "unlock the server room")["tool"] == "pacs.unlock_door"


def test_model_proposal_is_still_policed(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": '{"tool":"pacs.unlock_door","args":{"site":"eu-1","door":"D-LAB"}}', "label": "fake"})
    r = client.post("/api/task", json={"agent": "alarm-triage", "task": "open it"}).json()
    assert r["plan"]["source"] == "model" and r["outcome"]["decision"] == "deny"


def test_wrapped_incident_id_is_unwrapped():
    call = llm.parse('{"tool":"vms.get_clip","args":{"site":"west-1","camera":"CAM-4","incident":"incident inc-204"}}')
    assert call["args"]["incident"] == "INC-204"
