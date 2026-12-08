def plan(client, sample="agent-burst", sid="a"):
    return client.post("/api/plan", json={"session": sid, "sample": sample})


def test_health_and_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Tenant query latency planner" in client.get("/").text


def test_plan_note_verify(client):
    r = plan(client).json()
    assert r["plan"]["strategy"].startswith("per-tenant quotas") and "agent-sandbox" in r["manifest"]
    n = client.post("/api/note", json={"session": "a"}).json()
    assert n["tier"] == "offline" and n["grounded"]
    v = client.post("/api/verify", json={"session": "a"}).json()
    assert all(x["simulated_ms"] <= x["slo_ms"] for x in v["rows"])


def test_flow_and_audit_chain(client):
    plan(client, "growth")
    assert client.post("/api/apply", json={"session": "a"}).status_code == 409
    assert client.post("/api/approve", json={"session": "a", "approver": " "}).status_code == 422
    assert client.post("/api/approve", json={"session": "a", "approver": "ops"}).json()["status"] == "approved"
    done = client.post("/api/apply", json={"session": "a"}).json()
    assert done["simulated"] and [e["action"] for e in done["audit"]] == ["plan", "approve", "apply"]
    assert all(done["audit"][i]["prev"] == done["audit"][i - 1]["hash"] for i in (1, 2))
    assert client.post("/api/approve", json={"session": "a", "approver": "ops"}).status_code == 409


def test_degraded_plan_needs_reason(client):
    plan(client, "region-loss")
    assert client.post("/api/approve", json={"session": "a", "approver": "ops"}).status_code == 422
    r = client.post("/api/approve", json={"session": "a", "approver": "ops", "reason": "shed bronze until region returns"})
    assert r.status_code == 200 and r.json()["decision"]["degraded"]


def test_custom_and_errors(client):
    ex = client.get("/api/samples").json()["example"]
    assert client.post("/api/plan", json={"session": "c", "custom": ex}).status_code == 200
    assert client.post("/api/plan", json={"session": "c", "custom": {"workers": 1}}).status_code == 422
    assert client.post("/api/plan", json={"session": "c", "sample": "nope"}).status_code == 404
    assert client.get("/api/state", params={"session": "zzz"}).status_code == 404
    assert client.post("/api/plan", content=b"x" * 50_000, headers={"content-length": "50000"}).status_code == 413


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["passed"]
