from fastapi.testclient import TestClient

from release_gate.app import app

client = TestClient(app)


def test_guided_path(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").status_code == 200
    assert "drift gate" in client.get("/").text
    verdicts = {s["id"]: s["verdict"] for s in client.get("/api/scenarios").json()}
    assert verdicts == {"aws-saas": "PROMOTE", "gcp-saas": "HOLD", "customer-vpc": "HOLD",
                        "on-prem": "HOLD"}
    out = client.post("/api/analyze", json={"scenario": "gcp-saas"}).json()
    assert out["triage"]["source"] == "rules" and out["triage"]["cause"] == "D1"
    entry = client.post("/api/decide", json={"scenario": "gcp-saas", "approve": True,
                                             "approver": "t"}).json()
    assert entry["action"] == "reapply" and entry["executed"] == "simulated"
    assert client.get("/api/audit").json()["chain_ok"]


def test_own_plan_and_errors():
    plan = client.get("/api/scenarios/on-prem/plan").json()
    out = client.post("/api/analyze", json={"plan": plan, "explain": False}).json()
    assert out["decision"]["verdict"] == "HOLD"
    assert client.post("/api/analyze", json={"plan": {}}).status_code == 422
    assert client.post("/api/analyze", json={}).status_code == 422
    assert client.post("/api/analyze", json={"scenario": "nope"}).status_code == 404
