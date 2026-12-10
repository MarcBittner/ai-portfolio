def judge(client, sample="clean", sid="a"):
    return client.post("/api/judge", json={"session": sid, "sample": sample})


def test_health_and_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Mesh canary judge" in client.get("/").text


def test_judge_and_note_offline(client):
    r = judge(client, "cpu-bloat").json()
    assert r["result"]["verdict"] == "hold" and r["runbook"]
    n = client.post("/api/note", json={"session": "a"}).json()
    assert n["tier"] == "offline" and n["grounded"]


def test_full_flow_and_audit_chain(client):
    judge(client, "bad-migration")
    assert client.post("/api/apply", json={"session": "a"}).status_code == 409
    assert client.post("/api/approve", json={"session": "a", "action": "rollback", "approver": " "}).status_code == 422
    snap = client.post("/api/approve", json={"session": "a", "action": "rollback", "approver": "ops"}).json()
    assert snap["status"] == "approved" and not snap["decision"]["override"]
    assert "subset: canary" in snap["virtualservice"]
    done = client.post("/api/apply", json={"session": "a"}).json()
    assert done["simulated"] and done["status"] == "applied"
    audit = done["audit"]
    assert [e["action"] for e in audit] == ["verdict", "approve", "apply"]
    assert all(audit[i]["prev"] == audit[i - 1]["hash"] for i in range(1, len(audit)))
    assert client.post("/api/approve", json={"session": "a", "action": "hold", "approver": "ops"}).status_code == 409


def test_overrides(client):
    judge(client, "mtls-off")
    r = client.post("/api/approve", json={"session": "a", "action": "promote", "approver": "ops", "reason": "ship it anyway please"})
    assert r.status_code == 403 and "mTLS" in r.json()["error"]
    judge(client, "cpu-bloat", "b")
    r = client.post("/api/approve", json={"session": "b", "action": "promote", "approver": "ops"})
    assert r.status_code == 422
    r = client.post("/api/approve", json={"session": "b", "action": "promote", "approver": "ops", "reason": "cost accepted until the serializer fix ships"})
    assert r.status_code == 200 and r.json()["decision"]["override"]
    assert "against verdict hold" in r.json()["audit"][-1]["detail"]
    judge(client, "bad-migration", "c")
    assert client.post("/api/approve", json={"session": "c", "action": "promote", "approver": "ops", "reason": "long enough reason here"}).status_code == 403
    assert client.post("/api/approve", json={"session": "c", "action": "bogus", "approver": "ops"}).status_code == 422


def test_custom_window(client):
    from canary import data
    scn = data.generate("clean", 5)
    assert client.post("/api/judge", json={"session": "x", "custom": scn}).json()["result"]["verdict"] == "promote"
    assert client.post("/api/judge", json={"session": "x", "custom": {"canary": []}}).status_code == 422
    assert client.post("/api/judge", json={"session": "x", "sample": "nope"}).status_code == 404
    assert client.get("/api/state", params={"session": "zzz"}).status_code == 404


def test_oversized_body_rejected(client):
    r = client.post("/api/judge", content=b"x" * 50000, headers={"content-type": "application/json"})
    assert r.status_code == 413


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["passed"]


def test_note_limit(client):
    from canary.session import MAX_NOTES
    judge(client)
    for _ in range(MAX_NOTES):
        assert client.post("/api/note", json={"session": "a"}).status_code == 200
    assert client.post("/api/note", json={"session": "a"}).status_code == 429
