import pytest
from fastapi.testclient import TestClient

from patchgrader.api import app
from patchgrader.grader import TASKS, grade

GOOD = {
    "nan-loss": "logsoftmax",
    "kv-cache": "cache",
    "activation-memory": "checkpoint",
    "reproducible-training": "perrun",
}


@pytest.mark.parametrize(
    "task_id,patch_id", [(t.id, p.id) for t in TASKS.values() for p in t.patches]
)
def test_only_the_correct_patch_is_accepted(task_id, patch_id):
    result = grade(task_id, patch_id)
    expected = "ACCEPT" if patch_id == GOOD[task_id] else "REJECT"
    assert result["verdict"] == expected, result["checks"]


@pytest.mark.parametrize(
    "task_id,patch_id,failed",
    [
        ("nan-loss", "epsilon", "Loss matches the float64 reference"),
        ("kv-cache", "nooffset", "Same tokens as the reference"),
        ("activation-memory", "norng", "Gradients match the reference step"),
        ("reproducible-training", "sorted", "Held-out accuracy"),
    ],
)
def test_plausible_patch_fails_for_the_stated_reason(task_id, patch_id, failed):
    checks = {c["name"]: c["passed"] for c in grade(task_id, patch_id)["checks"]}
    assert checks[failed] is False


def test_trace_names_the_op_that_produced_the_first_non_finite_value():
    assert "log produced the first infinity" in grade("nan-loss", "original", 80)["note"]


def test_api_serves_page_and_grades():
    client = TestClient(app)
    assert client.get("/health").json() == {"status": "ok"}
    assert "ML task patch grader" in client.get("/").text
    body = client.post("/api/grade", json={"task": "nan-loss", "patch": "logsoftmax"}).json()
    assert body["verdict"] == "ACCEPT"
    assert client.post("/api/grade", json={"task": "nan-loss", "patch": "x"}).status_code == 404
