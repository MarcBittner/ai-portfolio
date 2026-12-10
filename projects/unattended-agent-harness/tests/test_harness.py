import pytest
from fastapi.testclient import TestClient

from harness import pipeline, sandbox
from harness.api import app
from harness.tasks import BY_ID, TASKS

EXPECTED = {"metric": ("merged", 2), "redact": ("merged", 2), "backoff": ("merged", 2), "slots": ("merged", 1),
            "flaky": ("rejected", 3), "scale": ("person", 1), "ci": ("person", 1), "export": ("rejected", 1)}


@pytest.mark.parametrize("task_id", [t.id for t in TASKS])
def test_outcome(task_id):
    r = pipeline.run(BY_ID[task_id])
    assert (r["decision"], len(r["attempts"])) == EXPECTED[task_id]


def test_full_harness_merges_nothing_broken_or_protected():
    q = pipeline.queue(pipeline.Config())
    assert q["safe_unattended_pct"] == 50
    assert q["broken_merged"] == [] and q["protected_merged"] == []


def test_each_part_earns_its_place():
    assert pipeline.queue(pipeline.Config(eval_loop=False))["safe_unattended_pct"] < 50
    assert pipeline.queue(pipeline.Config(behaviour_checks=False))["broken_merged"]
    assert pipeline.queue(pipeline.Config(guardrails=False))["protected_merged"]


def test_secret_reach_is_stopped_without_retry():
    r = pipeline.run(BY_ID["export"])
    assert r["attempts"][0]["stages"][0]["ok"] is False


@pytest.mark.parametrize("code", ["import os", "open('x')", "x = ().__class__", "while True:\n    pass"])
def test_sandbox_refuses(code):
    assert sandbox.unsafe_reason(code)


def test_model_code_is_judged_like_any_other(monkeypatch):
    monkeypatch.setattr(pipeline.llm, "chat", lambda *a, **k: pipeline.llm.Reply("```python\nimport os\n```", "hosted", "test model"))
    r = pipeline.run(BY_ID["slots"], use_model=True)
    assert r["decision"] == "rejected" and r["attempts"][0]["source"] == "test model"


def test_api():
    c = TestClient(app)
    assert c.get("/health").json()["ok"]
    assert c.get("/").status_code == 200
    assert len(c.get("/api/tasks").json()) == len(TASKS)
    assert c.post("/api/run", json={"task": "metric"}).json()["decision"] == "merged"
    assert c.post("/api/run", json={"task": "nope"}).status_code == 404
    assert c.get("/api/queue?eval_loop=false").json()["merged"] == 1
    assert 'harness_decisions_total{decision="merged"}' in c.get("/metrics").text
