from fastapi.testclient import TestClient

from agent_eval_desk import api

c = TestClient(api.app)


def test_health_and_page():
    assert c.get("/health").json()["ok"]
    assert "Agent" in c.get("/").text


def test_ask_creates_trace_and_metrics():
    r = c.post("/api/ask", json={"message": "Μπορώ να αλλάξω τη συνεδρία;", "model": "template-v1"}).json()
    assert r["lang"] == "el" and [s["name"] for s in r["spans"]][0] == "detect_language"
    assert any(t["id"] == r["id"] for t in c.get("/api/traces").json())
    assert c.get("/api/metrics").json()["window"] >= 1


def test_unknown_model_404():
    assert c.post("/api/ask", json={"message": "hi", "model": "nope"}).status_code == 404


def test_simulate_then_alert():
    c.post("/api/simulate", json={"model": "echo-v0", "n": 16})
    alerts = {a["id"]: a for a in c.get("/api/metrics").json()["alerts"]}
    assert alerts["guardrail_block_rate"]["firing"]


def test_benchmark_endpoint():
    b = c.post("/api/benchmark", json={"models": ["template-v1", "echo-v0"]}).json()
    assert b["cases"] == 16 and not b["models"]["echo-v0"]["gate"]["promote"]
