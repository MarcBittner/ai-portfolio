from fastapi.testclient import TestClient

from access_broker.api import app

c = TestClient(app)


def test_health_and_page():
    assert c.get("/health").json()["ok"]
    assert "agent-access-broker" in c.get("/").text


def test_request_approve_call_flow():
    r = c.post("/api/t1/request", json={"agent": "release-bot", "text": "Roll back payments in production, 10 minutes"}).json()
    assert r["decision"] == "needs_approval"
    assert c.post(f"/api/t1/approve/{r['pending']}", json={"approver": "dana"}).status_code == 403
    a = c.post(f"/api/t1/approve/{r['pending']}", json={"approver": "sam"}).json()
    jti = a["token"]["jti"]
    ok = c.post("/api/t1/call", json={"jti": jti, "tool": "deploy", "action": "write", "resource": "prod/payments"}).json()
    assert ok["ok"]
    bad = c.post("/api/t1/call", json={"jti": jti, "tool": "deploy", "action": "write", "resource": "prod/payments",
                                       "as_workload": "spiffe://corp.example/pod/x"}).json()
    assert not bad["ok"] and bad["auto_revoked"] == "release-bot"
    assert c.get("/api/t1/state").json()["chain_ok"]


def test_sessions_are_isolated():
    c.post("/api/t2/scenario/stolen-token")
    assert c.get("/api/t3/state").json()["alerts"] == []


def test_eval_endpoint_and_unknowns():
    assert c.get("/api/eval").json()["ok"]
    assert c.post("/api/t1/scenario/nope").status_code == 404
    assert c.post("/api/explain", json={"kind": "decision", "detail": "x"}).json()["tier"] == "offline"
