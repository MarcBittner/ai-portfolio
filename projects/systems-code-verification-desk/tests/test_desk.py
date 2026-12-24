import pytest
from fastapi.testclient import TestClient

from codeverify.api import app
from codeverify.build import build
from codeverify.runner import verify
from codeverify.tasks import catalog

client = TestClient(app)
TASKS = list(catalog().values())


@pytest.fixture(scope="module", autouse=True)
def compiled():
    build()


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t["id"])
def test_answer_passes_its_unit_tests_and_the_deeper_check_decides(task):
    unit, *deeper = verify(task, "candidate")
    assert unit["status"] == "pass", unit["output"]
    expected = "pass" if task["category"] == "none" else "fail"
    assert [r["status"] for r in deeper] == [expected] * len(deeper), deeper


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t["id"])
def test_correction_passes_every_layer(task):
    results = verify(task, "corrected")
    assert [r["status"] for r in results] == ["pass"] * len(results), results


def test_answers_are_hidden_until_a_review_is_written():
    listing = client.get("/api/tasks").json()["tasks"]
    assert all("why" not in t and "category" not in t for t in listing)
    body = {"verdict": "reject", "category": "data_race", "rationale": "bad"}
    assert client.post("/api/tasks/go-hit-counter/verify", json=body).status_code == 422
    body = {"verdict": "accept", "category": "data_race", "rationale": "one two three four five"}
    assert client.post("/api/tasks/go-hit-counter/verify", json=body).status_code == 422


def test_review_produces_a_dataset_record():
    body = {"verdict": "reject", "category": "data_race", "rationale": "Count reads the map without the lock."}
    reply = client.post("/api/tasks/go-hit-counter/verify", json=body).json()
    assert reply["truth"] == "reject" and reply["verdict_matches"] and reply["category_matches"]
    assert reply["record"]["corrected_solution"] != reply["record"]["model_answer"]
    assert "DATA RACE" in reply["candidate"][1]["output"]


def test_scoreboard_counts_false_passes():
    board = client.get("/api/scoreboard").json()
    assert (board["passed_tests"], board["false_passes"]) == (7, 6)
