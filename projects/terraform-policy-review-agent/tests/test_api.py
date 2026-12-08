import json

from tfpolicy.data import SAMPLES

SID = "test-session-1"
RDS = "AWS-RDS-001:aws_db_instance.patients"
SG = "AWS-NET-001:aws_security_group.bastion"


def analyze(client, **kw):
    r = client.post("/api/analyze", json={"session": SID, "sample": "main", **kw})
    assert r.status_code == 200, r.text
    return r.json()


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    html = client.get("/").text
    assert "Terraform policy review agent" in html and "Technical details" in html


def test_analyze_returns_ranked_findings_and_refactor(client):
    snap = analyze(client)
    assert len(snap["resources"]) == 23
    assert [p["id"] for p in snap["proposals"]][0] == "AWS-IAM-001:aws_iam_policy.deploy"
    assert len(snap["proposals"]) == 5
    assert snap["compose"][0]["resource_type"] == "aws_s3_bucket"


def test_apply_requires_approval(client):
    analyze(client)
    r = client.post(f"/api/proposals/{SG}/apply", json={"session": SID})
    assert r.status_code == 409 and "approval required" in r.json()["error"]


def test_approve_then_apply_removes_finding_and_audits(client):
    analyze(client)
    assert client.post(f"/api/proposals/{SG}/approve",
                       json={"session": SID, "approver": "dana"}).json()["status"] == "approved"
    out = client.post(f"/api/proposals/{SG}/apply", json={"session": SID}).json()
    assert out["findings_before"] == 5 and out["findings_after"] == 4
    assert SG not in [p["id"] for p in out["proposals"]]
    audit = out["audit"]
    assert [e["action"] for e in audit] == ["approve", "apply"]
    assert audit[1]["prev"] == audit[0]["hash"] and audit[0]["prev"] == "0" * 64


def test_blast_radius_blocks_oversized_change(client):
    analyze(client)
    r = client.post(f"/api/proposals/{RDS}/approve", json={"session": SID, "approver": "dana"})
    assert r.status_code == 409 and "blast radius 4 exceeds the limit of 3" in r.json()["error"]
    r = client.post(f"/api/proposals/{RDS}/apply", json={"session": SID})
    assert r.status_code == 409
    state = client.get("/api/state", params={"session": SID}).json()
    assert {p["id"]: p["status"] for p in state["proposals"]}[RDS] == "blocked"


def test_approver_name_required(client):
    analyze(client)
    r = client.post(f"/api/proposals/{SG}/approve", json={"session": SID, "approver": "  "})
    assert r.status_code == 422


def test_reject_and_double_approve(client):
    analyze(client)
    client.post(f"/api/proposals/{SG}/approve", json={"session": SID, "approver": "a"})
    r = client.post(f"/api/proposals/{SG}/approve", json={"session": SID, "approver": "a"})
    assert r.status_code == 409
    assert client.post(f"/api/proposals/{SG}/reject",
                       json={"session": SID, "approver": "a"}).json()["status"] == "rejected"


def test_sessions_are_isolated(client):
    analyze(client)
    client.post("/api/analyze", json={"session": "other-session", "sample": "clean"})
    client.post(f"/api/proposals/{SG}/approve", json={"session": SID, "approver": "a"})
    other = client.get("/api/state", params={"session": "other-session"}).json()
    assert other["proposals"] == [] and other["audit"] == []
    assert client.get("/api/state", params={"session": "never-seen"}).status_code == 404
    assert client.post("/api/analyze", json={"session": "../x", "sample": "main"}).status_code == 422


def test_bring_your_own_plan_and_bad_input(client):
    snap = analyze(client, plan=SAMPLES["holdout"]())
    assert len(snap["proposals"]) == 6 and snap["source"] == "pasted plan"
    r = client.post("/api/analyze", json={"session": SID, "plan": {"resource_changes": 5}})
    assert r.status_code == 422
    big = client.post("/api/analyze", content=b"x" * 600_000,
                      headers={"content-type": "application/json"})
    assert big.status_code == 413


def test_explain_offline_is_labelled(client):
    analyze(client)
    out = client.post("/api/explain", json={"session": SID, "id": SG}).json()
    assert out["tier"] == "offline" and "aws_security_group.bastion" in out["text"]


def test_explain_limit(client):
    analyze(client)
    for _ in range(30):
        assert client.post("/api/explain", json={"session": SID, "id": SG}).status_code == 200
    assert client.post("/api/explain", json={"session": SID, "id": SG}).status_code == 429


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["passed"] is True


def rpc(client, method, params=None, mid=1):
    return client.post("/mcp", json={"jsonrpc": "2.0", "id": mid, "method": method,
                                     "params": params or {}}).json()


def test_mcp_tools(client):
    assert rpc(client, "initialize")["result"]["serverInfo"]["name"] == "terraform-policy-review"
    names = [t["name"] for t in rpc(client, "tools/list")["result"]["tools"]]
    assert names == ["review_plan", "list_policies"]
    res = rpc(client, "tools/call", {"name": "review_plan",
                                     "arguments": {"plan": SAMPLES["main"]()}})
    body = json.loads(res["result"]["content"][0]["text"])
    assert len(body["findings"]) == 5 and body["refactors"] == ["compose:aws_s3_bucket"]
    assert rpc(client, "tools/call", {"name": "approve"})["error"]["code"] == -32602
    bad = rpc(client, "tools/call", {"name": "review_plan", "arguments": {"plan": {}}})
    assert bad["result"]["isError"] is True
    assert client.post("/mcp", content=b"{").json()["error"]["code"] == -32700
