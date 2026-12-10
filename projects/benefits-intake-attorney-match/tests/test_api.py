import pytest
from fastapi.testclient import TestClient

from intakematch.api import create_app
from intakematch.data import GUIDED


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(create_app())


def post(client, key, **extra):
    g = GUIDED[key]
    return client.post("/api/intakes", json={"story": g["story"], "state": g["state"], **extra}).json()


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Benefits intake" in client.get("/").text


def test_override_needs_a_reason(client):
    case = post(client, "appeal")
    other = [m["id"] for m in case["matches"] if not m["blocked"]][1]
    url = f"/api/intakes/{case['id']}/decision"
    assert client.post(url, json={"action": "send", "firm": other}).status_code == 409
    ok = client.post(url, json={"action": "send", "firm": other, "reason": "client asked for them"}).json()
    assert ok["status"] == "sent" and ok["overridden"]
    assert client.get("/api/dashboard").json()["override_rate"] == 1.0


def test_crisis_goes_first_and_cannot_be_sent(client):
    post(client, "gaps")
    case = post(client, "crisis")
    assert case["message"] is None
    assert client.get("/api/dashboard").json()["queue"][0]["id"] == case["id"]
    url = f"/api/intakes/{case['id']}/decision"
    assert client.post(url, json={"action": "send"}).status_code == 409
    assert client.post(url, json={"action": "called"}).json()["status"] == "called"


def test_bad_model_reply_is_replaced(client):
    case = post(client, "appeal", simulate_bad_model=True)
    assert case["message"]["source"] == "template" and case["message"]["rejected"]["problems"]


def test_only_a_passing_matcher_ships(client):
    assert client.post("/api/matcher/v2/ship").status_code == 409
    assert client.post("/api/matcher/v3/ship").json() == {"matcher": "v3"}
    assert client.get("/api/dashboard").json()["matcher"] == "v3"
