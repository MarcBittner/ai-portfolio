import pytest
from fastapi.testclient import TestClient

from podcap import rl
from podcap.app import app, model

client = TestClient(app)


@pytest.fixture(scope="module")
def day():
    return rl.compare(model(), (1.0, 1.0, 1.0))["results"]


def test_learned_policy_beats_the_baselines(day):
    assert day["rl"]["minutes_over"] == 0
    assert day["fixed"]["minutes_over"] > 0
    assert day["rl"]["cost"] < day["greedy"]["cost"]


def test_pages_and_api():
    assert client.get("/health").json() == {"status": "ok"}
    assert "pod take more load" in client.get("/").text
    assert len(client.get("/api/pod").json()["racks"]) == 12
    assert client.post("/api/ask", json={"add_kw": 24}).json()["feasible"]
    assert client.post("/api/run", json={"add_kw": 24, "fault": "crah"}).json()["status"] == "rolled_back"
    assert client.post("/api/ask", json={"add_kw": 0}).status_code == 422
