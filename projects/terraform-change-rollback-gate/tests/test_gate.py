import json
import subprocess
import sys

from fastapi.testclient import TestClient

from rollgate import evaluate
from rollgate.api import app
from rollgate.narrate import problem_with, whole_sentences
from rollgate.rules import review
from rollgate.samples import SAMPLES

client = TestClient(app)


def plan(name):
    return SAMPLES[name]["plan"]


def test_labelled_cases_all_correct_and_beat_the_shortcut_rule():
    result = evaluate.run()
    assert result["gate_correct"] == result["total"]
    assert result["baseline_correct"] < result["total"]


def test_blocked_plan_cannot_be_approved():
    r = client.post("/api/approve", json={"plan": plan("jobs-db-rename"), "approver": "lead", "met": []}).json()
    assert not r["approved"]


def test_approval_needs_every_precondition_and_a_name():
    p = plan("dispatch-release")
    pre = review(p).preconditions
    assert not client.post("/api/approve", json={"plan": p, "approver": "lead", "met": pre[:-1]}).json()["approved"]
    assert not client.post("/api/approve", json={"plan": p, "approver": " ", "met": pre}).json()["approved"]
    assert client.post("/api/approve", json={"plan": p, "approver": "lead", "met": pre}).json()["approved"]


def test_no_drill_when_there_is_no_rollback():
    assert client.post("/api/drill", json={"plan": plan("jobs-db-rename")}).status_code == 409
    assert client.post("/api/drill", json={"plan": plan("dispatch-release")}).json()["steps"]


def test_model_note_is_rejected_when_it_contradicts_the_review():
    r = review(plan("jobs-db-rename"))
    assert problem_with("This is safe to apply.", r)
    assert problem_with("The risk is aws_s3_bucket.logs.", r)
    assert problem_with("You can simply revert it.", r)
    assert not problem_with("aws_db_instance.jobs is destroyed and its data is lost.", r)


def test_cut_off_sentence_is_trimmed():
    assert whole_sentences("The database is destroyed. Roll back by") == "The database is destroyed."
    assert whole_sentences("Done.") == "Done."


def test_note_falls_back_to_code_without_a_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    n = client.post("/api/note", json={"plan": plan("open-ssh")}).json()
    assert n["source"].startswith("written by code")


def test_bad_plans_are_refused():
    assert client.post("/api/review", json={"plan": {"nope": 1}}).status_code == 422
    assert client.post("/api/review", json={"plan": {"resource_changes": [{"address": "x"}]}}).status_code == 422


def test_ci_exit_codes(tmp_path):
    for name, code in (("add-dashboard", 0), ("dispatch-release", 1), ("jobs-db-rename", 2)):
        f = tmp_path / "plan.json"
        f.write_text(json.dumps(plan(name)))
        assert subprocess.run([sys.executable, "-m", "rollgate", str(f)], env={"PYTHONPATH": ":".join(sys.path)}).returncode == code
