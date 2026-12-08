from fastapi.testclient import TestClient

from agent_arch_review.api import app

client = TestClient(app)


def test_health_and_index():
    assert client.get("/health").json()["ok"] is True
    assert "agent-deployment-architecture-review" in client.get("/").text


def test_analyze_offline_labels_source():
    d = client.post("/api/analyze", json={"customer": "harborline"}).json()
    assert d["score"] == 80 and "offline" in d["summary"]["source"]
    assert str(d["score"]) in d["summary"]["text"]


def test_generate_ready_and_blocked():
    ok = client.post("/api/generate", json={"customer": "harborline"}).json()
    bad = client.post("/api/generate", json={"customer": "ridgeview"}).json()
    assert ok["status"] == "ready" and ok["yaml"]
    assert bad["status"] == "blocked" and bad["yaml"] is None and bad["draft_yaml"]


def test_unknown_customer_404():
    assert client.post("/api/analyze", json={"customer": "nope"}).status_code == 404


def test_eval_endpoint():
    assert client.get("/api/eval").json()["gate_passed"] is True
