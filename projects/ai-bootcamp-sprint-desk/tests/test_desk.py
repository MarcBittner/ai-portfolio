from fastapi.testclient import TestClient

from sprint_desk import data
from sprint_desk.api import app
from sprint_desk.demo import bm25_rank, mrr
from sprint_desk.grader import grade_fellow, judge, run_tests
from sprint_desk.review import lesson_review

c = TestClient(app)


def test_over_long_lesson_is_flagged():
    long = {**data.LESSONS[1], "segments": [("a", 60), ("b", 40)]}
    r = lesson_review(long)
    assert not r["fits"] and r["over_by"] == 10


def test_drift_finds_removed_api_and_retired_model():
    r = lesson_review(data.LESSONS[1])
    assert {f["fix"] for f in r["findings"]} >= {"client.chat.completions.create", "gpt-4o-mini"}


def test_fix_makes_lesson_ready():
    r = c.post("/api/lessons/s3-l2/fix").json()
    assert r["fixed"] >= 2 and r["review"]["findings"] == []


def test_bm25_puts_relevant_doc_first_and_mrr_is_high():
    assert bm25_rank("what is mean reciprocal rank")[0]["id"] == "d3"
    assert mrr(bm25_rank) >= 0.8


def test_grader_good_and_bad_submissions():
    assert run_tests(data.GOOD)["checks"]["MRR at least 0.8"]
    assert not run_tests(data.NO_LOWER)["checks"]["tokenize lowercases"]


def test_infinite_loop_is_cut_off():
    assert "timed out" in run_tests(data.SLOW, timeout=1)["error"]


def test_missing_submission_is_behind():
    assert grade_fellow("x", "X", None, "")["behind"]


def test_judge_rubric():
    assert judge(data.GOOD_NOTE)["score"] == 3 and judge(data.THIN_NOTE)["score"] == 0


def test_teams_have_four_or_five_fellows_and_some_behind():
    teams = c.get("/api/teams").json()
    assert all(4 <= len(t["fellows"]) <= 5 for t in teams)
    assert sum(t["behind"] for t in teams) >= 3


def test_resubmit_regrades():
    r = c.post("/api/fellows/f7/submission", json={"code": data.GOOD, "note": data.GOOD_NOTE}).json()
    assert not r["behind"] and r["mrr"] >= 0.8


def test_health_and_index():
    assert c.get("/health").status_code == 200
    assert "Sprint desk" in c.get("/").text
