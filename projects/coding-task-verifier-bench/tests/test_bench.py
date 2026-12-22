import pytest
from fastapi.testclient import TestClient

from taskbench import engine, sandbox
from taskbench.api import app
from taskbench.catalog import TASKS

client = TestClient(app)


@pytest.mark.parametrize("key", TASKS)
def test_hardened_verifier_sorts_every_candidate(key):
    report = engine.audit(key, "hardened", pinned=True)
    assert report["ready"], report["problems"]


@pytest.mark.parametrize("key", TASKS)
def test_hardened_verifier_holds_on_another_seed(key):
    task = TASKS[key]
    for cand in task.candidates:
        valid = cand.valid and cand.key != "by_id"
        result = engine.run_once(task, task.solution(cand.key), "hardened", pinned=True, seed=7)
        assert result["passed"] is valid, (cand.key, result["detail"])


@pytest.mark.parametrize("key", ["stale_profile", "free_slots", "payment_match"])
def test_example_tests_let_a_wrong_answer_through(key):
    assert not engine.audit(key, "examples", runs=1)["ready"]


def test_unpinned_tie_rule_is_flagged_as_ambiguous():
    report = engine.audit("job_order", "hardened", runs=1)
    assert any("ambiguous" in p for p in report["problems"])


@pytest.mark.parametrize(
    "source",
    [
        "import os",
        "from collections import _sys",
        "x = ().__class__",
        "g = (i for i in [])\nx = g.gi_frame",
        "x = '{0.a}'.format",
        "def run_order(jobs):\n    return open('/etc/passwd').read()",
        "from functools import sys",
    ],
)
def test_solution_cannot_reach_outside(source):
    result = engine.run_once(TASKS["job_order"], source, "examples")
    assert not result["passed"]


def test_endless_loop_is_stopped():
    source = "def run_order(jobs):\n    while True:\n        pass"
    assert not engine.run_once(TASKS["job_order"], source, "examples")["passed"]


def test_oversized_source_is_refused():
    with pytest.raises(sandbox.Rejected):
        sandbox.check("#" * (sandbox.MAX_SOURCE + 1))


def test_api_serves_page_tasks_and_verdict():
    assert client.get("/health").json()["status"] == "ok"
    assert "verifier" in client.get("/").text
    assert len(client.get("/api/tasks").json()) == len(TASKS)
    ok = client.post(
        "/api/tasks/free_slots/verify",
        json={"source": TASKS["free_slots"].solution("reference")},
    ).json()
    assert ok["passed"]
    assert client.post("/api/tasks/nope/audit", json={}).status_code == 404
