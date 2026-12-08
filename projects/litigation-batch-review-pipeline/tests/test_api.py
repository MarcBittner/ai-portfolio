from fastapi.testclient import TestClient

from batch_review.api import app

c = TestClient(app)


def test_health_index_docs():
    assert c.get("/health").json()["ok"] is True
    assert "batch" in c.get("/").text.lower()
    d = c.get("/api/docs").json()
    assert len(d["docs"]) == 46 and d["live_set"]


def test_run_crash_resume_flow():
    c.post("/api/reset", json={"job": "t1"})
    a = c.post("/api/run", json={"job": "t1", "chaos": "flaky", "stop_after": 10}).json()
    assert a["summary"]["state"] == "interrupted"
    b = c.post("/api/run", json={"job": "t1", "chaos": "flaky"}).json()
    assert b["summary"]["skipped_as_done"] >= 8 and b["summary"]["state"] == "complete"
    assert any(i["status"] == "dead_letter" for i in b["items"])
    again = c.post("/api/run", json={"job": "t1", "chaos": "flaky"}).json()
    assert again["summary"]["processed_this_run"] == 0


def test_validation_and_live_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert c.post("/api/run", json={"chaos": "meltdown"}).status_code == 422
    assert c.post("/api/run", json={"mode": "live"}).status_code == 503
    assert c.get("/api/doc/NOPE").status_code == 404


def test_eval_endpoint():
    assert c.get("/api/eval").json()["passed"] is True
