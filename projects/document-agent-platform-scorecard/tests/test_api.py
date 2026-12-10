import pytest
from fastapi.testclient import TestClient

from docplatform.api import app

client = TestClient(app)


def test_page_and_health():
    assert client.get("/health").json() == {"ok": True}
    assert "Platform scorecard" in client.get("/").text


def test_guided_path(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    hour = client.get("/api/hour/bad_release").json()
    run = hour["runs"][0]["id"]
    assert len(client.get(f"/api/hour/bad_release/runs/{run}").json()["spans"]) == 5
    d = client.post("/api/diagnose/bad_release", json={"use_model": True}).json()
    assert d["cause"] == "bad_release"
    assert "no model answered" in d["note"]["source"]
    assert client.post("/api/apply/bad_release", json={}).status_code == 403
    done = client.post("/api/apply/bad_release", json={"approver": "Sam"}).json()
    assert done["after"]["summary"]["total_cost"] < done["before"]["summary"]["total_cost"]
    assert [a["result"] for a in done["audit"]][-2:] == ["refused: no approver", "applied (simulated)"]


@pytest.mark.parametrize("path,status", [("/api/hour/nope", 404), ("/api/hour/healthy/runs/x", 404)])
def test_unknown(path, status):
    assert client.get(path).status_code == status


def test_healthy_has_nothing_to_apply():
    assert client.post("/api/apply/healthy", json={"approver": "Sam"}).status_code == 409


def test_metrics():
    assert 'slo_burn_rate{scenario="bad_release",slo="cost"}' in client.get("/metrics").text
