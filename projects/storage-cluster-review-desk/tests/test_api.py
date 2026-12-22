import pytest
from fastapi.testclient import TestClient

from clusterreview.api import app

client = TestClient(app)


@pytest.mark.parametrize(
    "path", ["/", "/health", "/api/review", "/api/patching", "/metrics", "/alert-rules.yml", "/grafana-dashboard.json"]
)
def test_get(path):
    assert client.get(path).status_code == 200


def test_report_without_model():
    r = client.post("/api/report", json={"per_night": 4, "use_model": False}).json()
    assert r["summary"] and r["facts"] and r["rejected_draft"] is None


def test_wave_size_is_bounded():
    assert client.get("/api/patching?per_night=0").status_code == 422
