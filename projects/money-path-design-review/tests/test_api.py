import pytest
from fastapi.testclient import TestClient

from mpdr import api


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(api.app)


def test_health_and_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Money-path design review" in client.get("/").text


def test_review_sample(client):
    r = client.post("/api/review", json={"design": "premium-ledger"}).json()
    assert r["ranking"][0]["option"] == "outbox-postgres"
    assert r["decision"]["verdict"] == "approve with conditions" and "Decision record" in r["adr"]


def test_chosen_override_and_weights(client):
    r = client.post("/api/review", json={"design": "claims-payout", "chosen": "batch-rerun", "weights": {"cost": 5}}).json()
    assert r["decision"]["verdict"] == "reject"


@pytest.mark.parametrize("body,status", [
    ({"design": "x"}, 404),
    ({"weights": {"cost": -1}}, 422),
    ({"weights": {"vibes": 1}}, 422),
    ({"chosen": "nope"}, 422),
    ({"custom": {"options": {}}}, 422),
])
def test_bad_requests(client, body, status):
    assert client.post("/api/review", json=body).status_code == status


def test_rationale_offline_is_labelled(client):
    r = client.post("/api/rationale", json={"design": "premium-ledger"}).json()
    assert r["tier"] == "offline" and "no gateway" in r["label"] and "approve with conditions" in r["text"]
