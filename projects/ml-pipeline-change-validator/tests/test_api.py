from fastapi.testclient import TestClient

from mlpipe import llm, pipeline
from mlpipe.api import app

c = TestClient(app)


def setup_function():
    pipeline.CACHE.clear()


def test_pages_and_health():
    assert c.get("/health").json()["status"] == "ok"
    assert "ml-pipeline-change-validator" in c.get("/").text
    assert len(c.get("/api/scenarios").json()) == 6


def test_run_without_gateway_is_labelled(monkeypatch):
    monkeypatch.setattr(llm, "GATEWAY", "")
    r = c.post("/api/run", json={"scenario": "impute_zero", "model": True}).json()
    assert r["gate"]["verdict"] == "REJECT" and r["source"] == "rules"
    assert "unavailable" in r["status"]


def test_killed_run_then_resume():
    r = c.post("/api/run", json={"scenario": "killed"}).json()
    assert not r["ok"] and r["gate"]["verdict"] == "NO_RESULT"
    r2 = c.post("/api/run", json={"scenario": "killed", "resume": True}).json()
    assert r2["ok"] and r2["log"][0]["status"] == "cached"


def test_unknown_scenario():
    assert c.post("/api/run", json={"scenario": "x"}).status_code == 422


def test_model_note_checked(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("ACCEPT, AUC fell 7.", "fallback", "stub"))
    r = c.post("/api/run", json={"scenario": "impute_zero", "model": True}).json()
    assert r["source"] == "rules" and r["rejected"]
