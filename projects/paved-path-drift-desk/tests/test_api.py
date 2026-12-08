from fastapi.testclient import TestClient

from driftdesk.api import app
from driftdesk.samples import SAMPLES

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").json()["status"] == "ok"
    assert "drift desk" in client.get("/").text


def test_every_sample_scans():
    for s in SAMPLES:
        r = client.post("/api/scan", json={"text": s["text"], "live": s["live"]})
        assert r.status_code == 200 and r.json()["findings"]


def test_bad_input():
    assert client.post("/api/scan", json={"text": "hello"}).status_code == 422
    assert client.post("/api/fix", json={"text": SAMPLES[0]["text"], "finding_id": "x@y"}).status_code == 404


def test_program_view():
    p = client.get("/api/program").json()
    assert p["open"] == sum(t["open"] for t in p["teams"]) and p["roadmap"][0]["risk_per_week"] > 0
