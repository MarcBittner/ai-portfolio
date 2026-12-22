from fastapi.testclient import TestClient

from tadesk import analysis, grading
from tadesk.api import app
from tadesk.data import SUBMISSIONS

client = TestClient(app)


def test_strong_work_scores_high_and_weak_work_low():
    assert grading.review("s1")["suggested_score"] == 100
    assert grading.review("s2")["suggested_score"] < 50
    assert grading.review("s5")["suggested_score"] == 100


def test_invented_figures_and_copied_personal_data_are_flagged():
    flags = " ".join(grading.review("s6")["flags"])
    assert "200" in flags and "14" in flags and "Personal data" in flags
    assert not grading.review("s5")["flags"]


def test_phone_is_not_reported_from_prose_and_is_redacted():
    assert analysis.find_pii("We sold 1234 units in 2025.") == []
    assert "555-014-2290" not in analysis.redact("call 555-014-2290")


def test_every_template_feedback_passes_its_own_check():
    for s in SUBMISSIONS:
        d = client.get(f"/api/review/{s['id']}").json()
        assert client.post(f"/api/review/{s['id']}/check", json={"draft": d["feedback"]}).json()["problems"] == [], s["id"]


def test_bad_feedback_is_caught():
    problems = " ".join(grading.check_feedback("s1", 'You wrote "the robot does it all" and scored 87. Obviously add more.'))
    assert "not in the student's work" in problems and "87" in problems and "Reword" in problems


def test_class_plan_lists_missing_students_and_discussion():
    plan = client.get("/api/class").json()
    assert {"Student G", "Student H", "Student B"} <= {o["student"] for o in plan["outreach"]}
    assert len(plan["discussion"]) == 3


def test_reword_without_a_model_keeps_the_checked_template(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/review/s1/reword").json()
    assert r["source"].startswith("code template")


def test_unknown_submission_is_404():
    assert client.get("/api/review/nope").status_code == 404
