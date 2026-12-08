from fastapi.testclient import TestClient

from ictrag.api import app

client = TestClient(app)


def test_pages_load():
    assert client.get("/health").json()["ok"]
    assert "Which term governs" in client.get("/").text
    o = client.get("/api/overview").json()
    assert all(t["found"] for t in o["terms"])
    assert client.get("/pdf/ppa").headers["content-type"] == "application/pdf"
    assert client.get("/pdf/nope").status_code == 404


def test_eval_and_risk_endpoints():
    assert client.post("/api/eval", json={}).json()["passed"]
    assert client.post("/api/eval", json={"corrections": [{"key": "nope", "value": "1"}]}).status_code == 422
    assert client.post("/api/risk", json={"use_scanned_amendment": False}).json()["margin_days"] == 90
