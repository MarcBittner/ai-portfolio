import pytest
from fastapi.testclient import TestClient

from cockpit import api


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(api.app)


def test_health_problem_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert len(client.get("/api/problem").json()["blocks"]) == 7
    assert "<title>" in client.get("/").text


def test_run_and_claim_trace(client):
    r = client.get("/api/run").json()
    assert r["counts"]["claims"] == 13 and len(r["claimed_board"]) == 8
    cid = r["verified_board"][0]["claim_id"]
    c = client.get(f"/api/claim/{cid}").json()
    assert c["verdict"] == "verified" and c["review"]["ci_low"] > 0
    assert client.get("/api/claim/C-999").status_code == 404


def test_note_without_gateway_is_template_and_says_so(client):
    cid = client.get("/api/run").json()["verified_board"][0]["claim_id"]
    n = client.post("/api/note", json={"claim_id": cid}).json()
    assert n["model_written"] is False and n["tier"] == "offline" and "stands" in n["text"]


def test_user_experiment(client):
    good = client.post("/api/experiment", json={"blocks": ["lin", "sin", "x2x3"], "alpha": 1.0, "seeds": 3}).json()
    assert good["verdict"] == "verified"
    bad = client.post("/api/experiment", json={"blocks": ["lin"], "alpha": 1.0, "seeds": 1}).json()
    assert bad["verdict"] == "no claim"
    assert client.post("/api/experiment", json={"blocks": ["zzz"], "alpha": 1.0, "seeds": 1}).status_code == 422
