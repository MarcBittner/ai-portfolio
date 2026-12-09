from fastapi.testclient import TestClient

from figures.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json() == {"status": "ok"}
    assert "Estimate figure provenance" in c.get("/").text


def test_ask_and_checks():
    r = c.post("/api/ask", json={"question": "Why did the Northgate Tower estimate go up?", "use_model": False}).json()
    assert r["status"] == "ok" and r["plan"]["tool"] == "explain_change"
    assert all(f["check"]["agrees"] for f in r["figures"])


def test_validation():
    assert c.post("/api/ask", json={"question": "x"}).status_code == 422
    assert c.get("/api/estimate/E9").status_code == 404


def test_proposal_needs_approval_once():
    r = c.post("/api/ask", json={"question": "Raise HVAC 10% on Cedar Ridge Elementary", "use_model": False}).json()
    assert r["status"] == "proposal"
    pid = r["proposal"]["id"]
    assert c.post("/api/approve", json={"id": pid}).json()["entry"]["applied_to"] == "draft copy"
    assert c.post("/api/approve", json={"id": pid}).status_code == 409
    assert c.post("/api/approve", json={"id": "nope"}).status_code == 404


def test_eval_endpoint():
    assert c.get("/api/eval").json()["gate"] is True
    assert c.get("/api/eval?drift=true&agreement=false").json()["gate"] is False
