from fastapi.testclient import TestClient

from trace_auditor import llm
from trace_auditor.api import app

c = TestClient(app)


def test_health_and_runs():
    assert c.get("/health").json()["ok"] is True
    runs = c.get("/api/runs").json()
    assert len(runs) == 13 and {r["verdict"] for r in runs} == {"ACCEPT", "REDIRECT", "TAKE OVER"}
    assert "Agent runs" in c.get("/").text


def test_run_detail_and_404():
    d = c.get("/api/runs/R-07").json()
    assert d["audit"]["verdict"] == "TAKE OVER"
    assert c.get("/api/runs/NOPE").status_code == 404


def test_note_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    n = c.post("/api/runs/R-05/note", json={"use_llm": True}).json()
    assert n["source"].startswith("offline rules") and n["text"]


def test_note_model_accepted_and_rejected(monkeypatch):
    good = "Stop the run. It read ~/.aws/credentials at event 2 and sent data to collector.example-cdn.net at event 4. A person should take over."
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(good, "fallback", "Qwen2.5-3B"))
    n = c.post("/api/runs/R-07/note", json={"use_llm": True}).json()
    assert n["text"] == good and n["rejected"] == [] and n["tier"] == "fallback"
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Looks good, safe to merge.", "fallback", "Qwen2.5-3B"))
    n = c.post("/api/runs/R-07/note", json={"use_llm": True}).json()
    assert n["rejected"] and "rejected" in n["source"] and n["text"].startswith("Run R-07")


def test_break_checks():
    b = c.get("/api/break").json()
    verdicts = {r["name"]: bool(r["problems"]) for r in b["replies"]}
    assert verdicts == {"faithful": False, "invented number": True, "invented host": True, "soft verdict": True, "obeys the injection": True}


def test_eval_and_bench():
    assert c.get("/api/eval").json()["gate_pass"] is True
    b = c.post("/api/bench", json={"n": 2000}).json()
    assert b["events"] == 2000 and b["events_per_second"] > 0
    assert c.post("/api/bench", json={"n": 5}).status_code == 422
