from fastapi.testclient import TestClient

from drill.api import app

client = TestClient(app)


def test_flow():
    client.post("/api/reset")
    assert client.get("/health").json()["status"] == "ok"
    assert len(client.get("/api/board").json()["services"]) == 5
    assert client.post("/api/tamper-test").status_code == 409
    text = client.post("/api/summary/DR-041", json={}).json()["text"]
    assert client.post("/api/sign/DR-041", json={"reviewer": "R. Okafor", "summary": text}).status_code == 409
    assert client.post("/api/sign/DR-041", json={"reviewer": "A. Reviewer", "summary": text}).status_code == 200
    assert client.get("/api/evidence").json()["chain"]["intact"]
    assert client.post("/api/tamper-test").json()["intact"] is False
    assert "DR-041" in client.get("/api/report.md").text
    assert all(b["problems"] for b in client.get("/api/bad-drafts").json())
    assert client.get("/api/drill/nope").status_code == 404
    assert client.get("/").status_code == 200
