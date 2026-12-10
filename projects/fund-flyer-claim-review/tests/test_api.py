from fastapi.testclient import TestClient

from flyerdesk.api import app

client = TestClient(app)


def test_page_and_health():
    assert client.get("/health").json()["status"] == "ok"
    assert "claim by claim" in client.get("/").text


def test_review_flow():
    review = client.post("/api/reviews", json={"flyer": "growth"}).json()
    base = f"/api/reviews/{review['id']}"
    blocked = client.post(f"{base}/approve", json={"reviewer": "Ana"})
    assert blocked.status_code == 409 and blocked.json()["review"]["audit_intact"]
    fix = review["claims"][0]["suggestion"]
    body = {"action": "rewrite", "reviewer": "Ana", "text": fix}
    assert client.post(f"{base}/claims/0/decision", json=body).status_code == 200
    assert client.post(f"{base}/approve", json={"reviewer": "Ana"}).json()["status"] == "approved"
    assert client.post(f"{base}/claims/0/decision", json=body).status_code == 409


def test_without_gateway_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    review = client.post("/api/reviews", json={"flyer": "income"}).json()
    out = client.post(f"/api/reviews/{review['id']}/claims/0/propose", json={}).json()
    assert out["available"] is False and "No model gateway" in out["note"]


def test_bad_input():
    assert client.post("/api/reviews", json={"text": "hi"}).status_code == 422
    assert client.get("/api/reviews/nope").status_code == 404
