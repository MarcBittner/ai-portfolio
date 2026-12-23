import pytest
from fastapi.testclient import TestClient

from sretask import review, sim
from sretask.api import app
from sretask.tasks import TASKS

client = TestClient(app)


@pytest.mark.parametrize("task_id", TASKS)
def test_hardened_checks_are_right_on_every_candidate(task_id):
    proof = review.prove(task_id, "hardened")
    assert proof["ready"], [r["name"] for r in proof["rows"] if not r["right"]]


@pytest.mark.parametrize("task_id", TASKS)
def test_first_draft_checks_can_be_fooled(task_id):
    proof = review.prove(task_id, "draft")
    assert any(r["passed"] and not r["wanted"] for r in proof["rows"])


def test_review_verdicts():
    failed = {k: [i["item"] for i in review.checklist(k)["items"] if not i["passed"]] for k in review.SUBMISSIONS}
    assert "Every shortcut fails" in failed["s1"]
    assert failed["s2"] == ["A different valid solution also passes"]
    assert failed["s3"] == ["The prompt does not give the answer away"]
    assert failed["s4"] == []


def test_accept_needs_judgement_and_clean_checklist():
    both = list(review.JUDGEMENT)
    assert client.post("/api/reviews/s4", json={"verdict": "accept"}).status_code == 409
    assert client.post("/api/reviews/s4", json={"verdict": "accept", "ticked": both}).status_code == 200
    assert client.post("/api/reviews/s1", json={"verdict": "accept", "ticked": both}).status_code == 409
    assert client.post("/api/reviews/s1", json={"verdict": "send back"}).status_code == 409
    assert client.post("/api/reviews/s1", json={"verdict": "send back", "comment": "why"}).status_code == 200


@pytest.mark.parametrize("text", ["{", "a: &x [1]\nb: *x", "- 1", "spec: {replicas: many}", "x" * 30_000, "spec: [1]", "spec: {template: 3}"])
def test_bad_files_are_a_failed_check_not_a_crash(text):
    r = client.post("/api/tasks/oom-loop/check", json={"files": {"deployment.yaml": text, "alerts.yaml": ""}})
    assert r.status_code == 200 and r.json()["passed"] is False


@pytest.mark.parametrize("task_id", TASKS)
def test_wrong_shapes_never_crash(task_id):
    for text in ["spec: [1]", "groups: 3", "groups: [{rules: 7}]", "spec: {strategy: 2}"]:
        files = {"deployment.yaml": text, "alerts.yaml": text}
        r = client.post(f"/api/tasks/{task_id}/check", json={"files": files})
        assert r.status_code == 200 and r.json()["passed"] is False


def test_alert_needs_the_full_for_window():
    rule = {"op": ">", "value": 0.5, "for": 2}
    assert sim.first_firing(rule, [1, 1, 0, 1, 1, 1]) == 5


def test_pages_and_unknown_task():
    assert client.get("/health").json() == {"status": "ok"}
    assert "proving ground" in client.get("/").text
    assert len(client.get("/api/tasks").json()) == 3
    assert client.post("/api/tasks/nope/prove").status_code == 404
