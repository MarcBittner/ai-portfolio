from fastapi.testclient import TestClient

from cmdesk.api import app

client = TestClient(app)


def test_page_setup_and_ask():
    assert client.get("/health").json() == {"ok": True}
    assert "Cleared model desk" in client.get("/").text
    assert client.get("/api/setup").json()["people"]["lee"]["can_read"]
    r = client.post("/api/ask", json={"person": "dana", "question": "Which AI tools may I use?"})
    assert r.json()["decision"] == "answered" and r.headers["cache-control"] == "private, no-store"
    assert client.post("/api/ask", json={"person": "dana", "question": "a"}).status_code == 422
