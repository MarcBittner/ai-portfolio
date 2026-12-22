import pytest
from fastapi.testclient import TestClient

from agentattrib.api import app
from agentattrib.experiment import attribute, compare, mcnemar_p, resolve
from agentattrib.feedback import CASES
from agentattrib.harness import BASELINE, run_trial
from agentattrib.tasks import TASKS

client = TestClient(app)


def test_same_configuration_shows_no_change():
    result = compare(BASELINE, BASELINE, 5)
    assert (result["broke"], result["fixed"], result["verdict"]) == (0, 0, "No clear change")


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_every_complaint_reproduces_as_a_regression(case):
    assert compare(BASELINE, resolve(case["release"]), 5)["verdict"] == "Regression"


@pytest.mark.parametrize("case_id,factor", [("units", "model"), ("totals", "paging"), ("flaky", "environment")])
def test_attribution_names_the_harness_change(case_id, factor):
    release = next(c["release"] for c in CASES if c["id"] == case_id)
    assert attribute(BASELINE, resolve(release), 5)["rows"][0]["factor"] == factor


def test_units_fault_needs_both_the_tool_and_the_model_or_prompt():
    task = TASKS[0]
    new_tool = resolve({"tools": "v2 (basis points)"})
    assert run_trial(task, new_tool, 0).failure != "wrong unit"
    broken = resolve(CASES[0]["release"])
    assert run_trial(task, broken, 0).failure == "wrong unit"


def test_first_page_only_undercounts_long_results():
    task = next(t for t in TASKS if t.kind == "exposure")
    trial = run_trial(task, resolve({"paging": "first page only"}), 0)
    assert trial.failure == "missed rows" and trial.answer < task.expected


def test_mcnemar():
    assert mcnemar_p(0, 0) == 1.0
    assert mcnemar_p(10, 0) == pytest.approx(2 / 1024)


def test_api():
    assert client.get("/health").json()["status"] == "ok"
    assert "Why did the agent get worse?" in client.get("/").text
    assert client.post("/api/compare", json={"candidate": {"model": "nope"}}).status_code == 422
    assert client.post("/api/trace", json={"config": {}, "task": "util-1", "trial": 0}).json()["trace"]
