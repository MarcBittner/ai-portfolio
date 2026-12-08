from fastapi.testclient import TestClient

from search_eval.api import app
from search_eval.evaluate import run

client = TestClient(app)


def test_health_and_index():
    assert client.get("/health").json()["ok"] is True
    assert "search-api-eval-for-agents" in client.get("/").text


def test_benchmark_generate_diagnose_flow():
    b = client.post("/api/benchmark", json={"prospect": "scout"}).json()
    assert b["winner"] == "hybrid_fresh" and len(b["rows"]) == 4
    bad = client.post("/api/generate", json={"prospect": "regwatch"}).json()
    assert bad["status"] == "blocked" and bad["handoff"] is None
    d = client.post("/api/diagnose", json={"prospect": "regwatch", "config": bad["config"]}).json()
    assert d["cause"] == "domain_typo"
    ok = client.post("/api/generate", json={"prospect": "devdocs"}).json()
    assert ok["status"] == "ready" and ok["handoff"]


def test_ask_and_case_offline():
    a = client.post("/api/ask", json={"prospect": "devdocs", "question": "q4"}).json()
    assert "24 hours" in a["answer"] and a["source"].startswith("offline")
    assert client.post("/api/case", json={"prospect": "scout"}).json()["text"].startswith("Recommend")


def test_bad_input():
    assert client.post("/api/benchmark", json={"prospect": "nope"}).status_code == 404
    assert client.post("/api/ask", json={"prospect": "scout", "question": "q9"}).status_code == 404
    assert client.post("/api/diagnose", json={"prospect": "scout", "config": {"backend": "x"}}).status_code == 422


def test_eval_gate_and_reproducible():
    a = run()
    assert a["gate_pass"], a["gate"]
    assert a["digest"] == run()["digest"]
    assert client.get("/api/eval").json()["gate_pass"]
