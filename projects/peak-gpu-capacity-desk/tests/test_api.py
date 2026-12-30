from fastapi.testclient import TestClient

from peakdesk.main import app

client = TestClient(app)

def test_page_health_and_sample():
    assert "Peak Capacity Desk" in client.get("/").text
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/api/sample").json()["services_csv"].startswith("name,owner")

def test_plan_and_its_errors():
    assert client.post("/api/plan", json={"multiplier": 1.3}).status_code == 200
    bad = client.post("/api/plan", json={"services_csv": "nope"})
    assert bad.status_code == 422 and "header" in bad.json()["detail"]
    assert client.post("/api/plan", json={"multiplier": 9}).status_code == 422
    assert client.post("/api/plan", json={"counts": {"H100": -1}}).status_code == 422
