def draft(client, sample="transcript-scorer", sid="a"):
    return client.post("/api/draft", json={"session": sid, "sample": sample})


def test_health_and_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Two-cloud golden path" in client.get("/").text


def test_draft_findings_and_explain(client):
    r = draft(client).json()
    assert r["blocking"] == 5 and len(r["findings"]) == 6
    ex = client.post("/api/explain", json={"session": "a", "rule_id": "GP-001"}).json()
    assert ex["tier"] == "offline" and ex["grounded"]


def test_gated_flow(client):
    draft(client)
    assert client.post("/api/approve", json={"session": "a", "approver": "ops"}).status_code == 409
    assert client.post("/api/fix", json={"session": "a"}).json()["findings"] == []
    assert client.post("/api/approve", json={"session": "a", "approver": "ops"}).json()["status"] == "approved"
    done = client.post("/api/provision", json={"session": "a"}).json()
    assert done["simulated"] and done["status"] == "provisioned"


def test_gate_endpoint(client):
    assert len(client.get("/api/changes").json()["changes"]) == 5
    r = client.post("/api/gate", json={"change": "+  publicly_accessible = true"}).json()
    assert not r["passed"] and r["violations"][0]["rule_id"] == "CG-002"
    assert client.post("/api/gate", json={"change": ""}).status_code == 422


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["passed"]
