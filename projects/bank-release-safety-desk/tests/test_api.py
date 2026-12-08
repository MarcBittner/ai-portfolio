def draft(client, sample, sid="t1"):
    r = client.post("/api/draft", json={"session": sid, "sample": sample})
    assert r.status_code == 200
    return r.json()


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Bank release safety desk" in client.get("/").text


def test_approval_needs_clear_gate_then_release_is_simulated(client):
    snap = draft(client, "month-end-migration")
    assert snap["blocking"] == 4
    r = client.post("/api/approve", json={"session": "t1", "approver": "me"})
    assert r.status_code == 409 and "blocking" in r.json()["error"]
    assert client.post("/api/release", json={"session": "t1"}).status_code == 409
    snap = client.post("/api/fix", json={"session": "t1"}).json()
    assert snap["blocking"] == 0
    assert client.post("/api/approve", json={"session": "t1", "approver": ""}).status_code == 422
    assert client.post("/api/approve", json={"session": "t1", "approver": "rm"}).json()["status"] == "approved"
    assert client.post("/api/fix", json={"session": "t1"}).status_code == 409
    out = client.post("/api/release", json={"session": "t1"}).json()
    assert out["status"] == "released" and out["result"]["rolled_back"] is False
    rec = client.get("/api/record", params={"session": "t1"}).json()
    assert rec["controls"]["CC8.1 change authorized"]["approver"] == "rm" and rec["open_findings"] == []
    assert rec["audit_head"] == out["audit"][-1]["hash"]


def test_audit_chain_links(client):
    snap = client.post("/api/fix", json={"session": "t1"}).status_code
    assert snap == 404
    s = draft(client, "iam-and-nodes")
    s = client.post("/api/fix", json={"session": "t1"}).json()
    a = s["audit"]
    assert all(a[i]["prev"] == a[i - 1]["hash"] for i in range(1, len(a)))


def test_budget_freeze_blocks_approval_until_budget_recovers(client):
    draft(client, "library-bump")
    s = client.post("/api/budget", json={"session": "t1", "used_min": 22}).json()
    assert [f["rule_id"] for f in s["findings"]] == ["CH-007"] and s["blocking"] == 1
    assert client.post("/api/fix", json={"session": "t1", "rule_id": "CH-007"}).status_code == 422
    assert client.post("/api/approve", json={"session": "t1", "approver": "rm"}).status_code == 409
    s = client.post("/api/budget", json={"session": "t1", "used_min": 5}).json()
    assert s["blocking"] == 0


def test_simulate_and_notice_offline(client):
    draft(client, "month-end-migration")
    r = client.post("/api/simulate", json={"session": "t1"}).json()["result"]
    assert r["tripped"] == "25% of banks"
    n = client.post("/api/notice", json={"session": "t1"}).json()
    assert n["tier"] == "offline" and "account-opening-api" in n["text"]


def test_bad_inputs(client):
    assert client.post("/api/draft", json={"session": "x", "sample": "nope"}).status_code == 404
    assert client.post("/api/draft", json={"session": "x", "text": "  "}).status_code == 422
    assert client.post("/api/budget", json={"session": "x", "used_min": 1}).status_code == 404
    assert client.post("/api/draft", json={"session": "x", "text": "a" * 5000}).status_code in (413, 422)
    assert client.get("/api/state", params={"session": "zz"}).status_code == 404
