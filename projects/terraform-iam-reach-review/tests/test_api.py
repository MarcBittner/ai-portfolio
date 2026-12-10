from fastapi.testclient import TestClient

from iamreach.api import app

client = TestClient(app)


def make(scenario):
    return client.post("/api/reviews", json={"scenario": scenario}).json()


def test_health_and_page():
    assert client.get("/health").json()["status"] == "ok"
    assert "IAM" in client.get("/").text


def test_gate(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    for scenario, code in (("shared-role", 409), ("partial-read", 409), ("narrow-grant", 409), ("internal-read", 200)):
        rev = make(scenario)
        assert client.post(f"/api/reviews/{rev['id']}/approve", json={"approver": "data owner"}).status_code == code
    rev = make("shared-role")
    assert client.post(f"/api/reviews/{rev['id']}/narrate").json()["narration"]["source"] == "rules"


def test_pasted_plan_round_trip_and_bad_input():
    body = client.get("/api/scenarios/shared-role/input").json()
    assert client.post("/api/reviews/plan", json=body).json()["verdict"]["decision"] == "block"
    for bad in ({}, {"resource_changes": [1]}, {"resource_changes": [{"address": "a", "type": "aws_lambda_function", "change": {"after": 5}}]}):
        assert client.post("/api/reviews/plan", json={"plan": bad}).status_code == 422
