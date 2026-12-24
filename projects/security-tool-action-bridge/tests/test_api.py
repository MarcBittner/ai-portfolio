import pytest
from fastapi.testclient import TestClient

from action_bridge.api import app


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    with TestClient(app) as c:
        c.post("/api/reset")
        yield c


def test_guided_path_over_http(client):
    assert client.get("/health").status_code == 200
    assert client.post("/api/calls/call-1/run", json={"fault": "after"}).status_code == 409
    assert client.post("/api/calls/call-1/agent-pick").status_code == 200
    late = client.post("/api/calls/call-1/run", json={"fault": "after"})
    assert late.status_code == 424
    assert late.json()["call"]["status"] == "unknown"
    done = client.post("/api/calls/call-1/read-back")
    assert done.json()["call"]["status"] == "in force"
    assert client.post("/api/reset").json()["calls"][0]["status"] == "waiting"


def test_bad_input(client):
    assert client.post("/api/calls/nope/run", json={}).status_code == 404
    assert client.post("/api/calls/call-1/run", json={"fault": "explode"}).status_code == 422
    assert client.post("/api/calls/call-1/pick", json={"device": "x"}).status_code == 422
