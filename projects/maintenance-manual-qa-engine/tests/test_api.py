from fastapi.testclient import TestClient

from mmqa.api import app

c = TestClient(app)


def test_health_and_info():
    assert c.get("/health").json() == {"status": "ok"}
    assert c.get("/api/info").json()["chunks"]["layout"] > c.get("/api/info").json()["chunks"]["naive"] - 10


def test_ask_and_validation():
    r = c.post("/api/ask", json={"question": "How do I replace the return-line filter?"}).json()
    assert r["citations"][0]["id"] == "HPU-3.1" and r["warnings"]
    assert c.post("/api/ask", json={"question": "hello there", "chunker": "x"}).status_code == 422
    assert c.post("/api/ask", json={"question": "hi"}).status_code == 422


def test_model_off_when_no_gateway():
    r = c.post("/api/ask", json={"question": "torque for RV-77", "use_model": True}).json()
    assert "unavailable" in r["source"]


def test_eval_endpoint_and_page():
    assert c.get("/api/eval").json()["gate_failures"] == []
    assert "maintenance" in c.get("/").text.lower()
