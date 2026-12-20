from fastapi.testclient import TestClient

from lakehouse_agent.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json()["status"] == "ok"
    assert "lakehouse" in c.get("/").text.lower()


def test_eval_and_gate():
    base = c.get("/api/eval").json()
    assert base["alerts"] and "gate" not in base
    fixed = c.get("/api/eval?payout_rule=true").json()
    assert fixed["gate"]["pass"] and fixed["totals"]["accuracy"] > base["totals"]["accuracy"]


def test_pipeline_and_ask_and_run():
    assert c.get("/api/pipeline?batches=2").json()["tables"]["demo.silver.companies"] == 29
    assert c.get("/api/ask?q=weekly ticket volume").json()["answered"]
    assert not c.get("/api/ask?q=hello").json()["answered"]
    assert c.get("/api/run/T0001").json()["run_id"].startswith("r-")


def test_note_offline_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert c.post("/api/note").json()["model"]["tier"] == "offline"
