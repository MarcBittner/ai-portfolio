def test_run_update_and_approve(client):
    assert client.get("/health").json()["status"] == "ok"
    assert len(client.get("/api/scenarios").json()) == 6
    run = client.post("/api/run", json={"scenario": "ios"}).json()
    assert run["platforms"]["ios"]["verdict"] == "roll back"
    assert client.post(f"/api/update/{run['run']}").json()["text"].startswith("Decision:")
    ok = client.post("/api/decide", json={"run": run["run"], "action": "follow", "approver": "eng-lead"})
    assert ok.json()["audit"][-1]["what"] == "follow"


def test_override_needs_a_reason(client):
    run = client.post("/api/run", json={"scenario": "cost"}).json()["run"]
    body = {"run": run, "action": "launch anyway", "approver": "eng-lead"}
    assert client.post("/api/decide", json=body).status_code == 422
    assert client.post("/api/decide", json={**body, "reason": "launch week, budget approved"}).status_code == 200


def test_safety_gate_cannot_be_overridden(client):
    run = client.post("/api/run", json={"scenario": "unsafe"}).json()["run"]
    res = client.post("/api/decide", json={"run": run, "action": "launch anyway", "approver": "ceo", "reason": "we really need this"})
    assert res.status_code == 409


def test_unknown_scenario(client):
    assert client.post("/api/run", json={"scenario": "nope"}).status_code == 404
