import pytest
from fastapi.testclient import TestClient

from mdmdesk import mdm
from mdmdesk.api import app
from mdmdesk.store import AUTHOR, Refused, Workspace

client = TestClient(app)
QA = "Elena, quality assurance"


def rpc(person, method, params=None, sid="t"):
    return client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
                       headers={"Authorization": f"Bearer demo-{person}", "X-Demo-Session": sid})


def test_same_tax_id_merges_and_lookalike_names_stay_apart():
    groups = mdm.match()
    assert len(groups) == 5
    summit = [g for g in groups if g["name"].startswith("Summit")]
    assert len(summit) == 2 and all(g["warning"] for g in summit)
    assert next(g for g in groups if g["name"].startswith("Northlake"))["spend_usd"] == 508500


def test_tools_see_only_golden_records():
    ws = Workspace()
    before = ws.call_tool("fin", "supplier_spend")
    assert before["rows"] == [] and before["not_yet_mastered"]["suppliers"] == 5
    ws.approve_merge("G1")
    assert [r["spend_usd"] for r in ws.call_tool("fin", "supplier_spend")["rows"]] == [508500]


def test_mcp_lists_and_runs_only_assigned_tools():
    assert rpc("clin", "initialize").json()["result"]["serverInfo"]["name"] == "clinical-master-data"
    assert [t["name"] for t in rpc("clin", "tools/list").json()["result"]["tools"]] == ["site_enrollment"]
    assert rpc("help", "tools/list").json()["result"]["tools"] == []
    refusal = rpc("clin", "tools/call", {"name": "supplier_bank_details"}).json()["result"]
    assert refusal["isError"] and "not assigned" in refusal["content"][0]["text"]


def test_mcp_rejects_bad_requests():
    assert rpc("nobody", "tools/list").status_code == 401
    assert client.post("/mcp", content=b"{").status_code == 400
    assert rpc("fin", "resources/list").json()["error"]["code"] == -32601


def test_change_must_be_tested_and_pass():
    ws = Workspace()
    with pytest.raises(Refused, match="Run the protocol"):
        ws.release("clin-spend", AUTHOR)
    assert not ws.test_change("helpdesk-all")["passed"]
    with pytest.raises(Refused, match="failed"):
        ws.release("helpdesk-all", QA)
    ws.test_change("clin-spend")
    ws.release("clin-spend", AUTHOR)
    assert ws.call_tool("clin", "supplier_spend")


def test_gxp_change_needs_quality_and_results_go_stale():
    ws = Workspace()
    ws.test_change("fin-enrol")
    with pytest.raises(Refused, match="GxP"):
        ws.release("fin-enrol", AUTHOR)
    ws.test_change("clin-spend")
    ws.release("clin-spend", AUTHOR)
    with pytest.raises(Refused, match="stale"):
        ws.release("fin-enrol", QA)
    ws.test_change("fin-enrol")
    assert ws.release("fin-enrol", QA)["approver"] == QA


def test_audit_chain_links():
    ws = Workspace()
    ws.approve_merge("G1")
    ws.test_change("clin-spend")
    assert ws.audit[1]["prev"] == ws.audit[0]["hash"]


def test_evidence_pack_downloads_after_release():
    head = {"X-Demo-Session": "ev"}
    assert client.get("/api/evidence/clin-spend?session=ev").status_code == 404
    client.post("/api/test-change", json={"change": "clin-spend"}, headers=head)
    assert client.post("/api/release", json={"change": "clin-spend", "approver": AUTHOR}, headers=head).status_code == 200
    pack = client.get("/api/evidence/clin-spend?session=ev").json()
    assert pack["terraform"].startswith("+ resource") and pack["audit_trail"]
    assert client.get("/").status_code == 200 and client.get("/health").json() == {"status": "ok"}
