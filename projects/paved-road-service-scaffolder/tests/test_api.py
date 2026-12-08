def draft(client, sample="payout-webhook", sid="a"):
    return client.post("/api/draft", json={"session": sid, "sample": sample})


def test_health_and_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Paved-road" in client.get("/").text


def test_draft_findings_and_explain(client):
    r = draft(client).json()
    assert r["blocking"] == 5 and len(r["findings"]) == 6
    ex = client.post("/api/explain", json={"session": "a", "rule_id": "PR-001"}).json()
    assert ex["tier"] == "offline" and ex["grounded"]


def test_approve_blocked_until_fixed(client):
    draft(client)
    r = client.post("/api/approve", json={"session": "a", "approver": "ops"})
    assert r.status_code == 409 and "blocking" in r.json()["error"]
    assert client.post("/api/provision", json={"session": "a"}).status_code == 409


def test_full_flow_and_audit_chain(client):
    draft(client)
    snap = client.post("/api/fix", json={"session": "a"}).json()
    assert snap["findings"] == []
    assert client.post("/api/approve", json={"session": "a", "approver": " "}).status_code == 422
    snap = client.post("/api/approve", json={"session": "a", "approver": "ops"}).json()
    assert snap["status"] == "approved"
    assert client.post("/api/fix", json={"session": "a"}).status_code == 409
    done = client.post("/api/provision", json={"session": "a"}).json()
    assert done["simulated"] and done["status"] == "provisioned"
    audit = done["audit"]
    assert all(audit[i]["prev"] == audit[i - 1]["hash"] for i in range(1, len(audit)))
    assert audit[-1]["action"] == "provision"


def test_single_fix_and_unknown(client):
    draft(client)
    snap = client.post("/api/fix", json={"session": "a", "rule_id": "PR-002"}).json()
    assert "PR-002" not in {f["rule_id"] for f in snap["findings"]}
    assert client.post("/api/fix", json={"session": "a", "rule_id": "PR-002"}).status_code == 404


def test_custom_text_and_validation(client):
    r = client.post("/api/draft", json={"session": "b", "text": "A service called my-api, internal only. Team x, cost center c1. Staging and prod."})
    assert r.status_code == 200 and r.json()["spec"]["name"] == "my-api"
    assert client.post("/api/draft", json={"session": "b", "text": "  "}).status_code == 422
    assert client.post("/api/draft", json={"session": "b", "sample": "nope"}).status_code == 404
    assert client.get("/api/state", params={"session": "zzz"}).status_code == 404


def test_oversized_body_rejected(client):
    r = client.post("/api/draft", content=b"x" * 30000, headers={"content-type": "application/json"})
    assert r.status_code == 413


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["passed"]


def test_explain_limit(client):
    from paveroad.session import MAX_EXPLAINS
    draft(client)
    for _ in range(MAX_EXPLAINS):
        assert client.post("/api/explain", json={"session": "a", "rule_id": "PR-001"}).status_code == 200
    assert client.post("/api/explain", json={"session": "a", "rule_id": "PR-001"}).status_code == 429
