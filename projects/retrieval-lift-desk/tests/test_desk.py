from fastapi.testclient import TestClient

from liftdesk import retrieval, study
from liftdesk.api import app

client = TestClient(app)


def test_scores_are_marked_against_known_answers():
    assert retrieval.ndcg([5, 1, 2], 5) == 1.0
    assert retrieval.ndcg([1, 2, 5], 5) == 0.5
    assert retrieval.ndcg([1, 2, 3], 5) == 0.0
    report = retrieval.evaluate()
    for name in ("keyword", "vector", "hybrid"):
        row = report["systems"][name]
        assert 0 < row["recall3"] <= 1 and row["recall1"] <= row["recall3"]


def test_exact_code_is_found_by_keyword_search():
    top = retrieval.search("ERR-4012", "keyword")["results"][0]
    assert "ERR-4012" in top["text"]


def test_no_answer_when_nothing_supports_one():
    assert retrieval.search("zzz qqq vvv", "hybrid")["answer"] is None


def test_adjusted_estimate_is_nearer_the_planted_effect_than_the_naive_one():
    out = study.adoption(effect=1.5, selection=3.0, drift=0.0)
    assert abs(out["did"]["estimate"] - 1.5) < abs(out["naive"]["estimate"] - 1.5)
    assert out["placebo"]["passes"] and out["claim"] is not None


def test_no_claim_when_adopters_were_already_pulling_away():
    out = study.adoption(effect=0.0, selection=3.0, drift=0.5)
    assert not out["placebo"]["passes"] and out["claim"] is None


def test_lost_logs_block_the_ab_decision():
    assert study.ab_test(lift=0.06, lost=0.0)["decision"] == "ship"
    broken = study.ab_test(lift=0.06, lost=0.1)
    assert broken["srm"]["fails"] and broken["decision"] == "blocked"


def test_cuped_narrows_the_interval():
    out = study.ab_test(lift=0.03, lost=0.0)
    assert out["cuped"]["half_width"] < out["plain"]["half_width"]


def test_shown_sql_is_the_sql_that_runs():
    out = client.get("/api/adoption").json()
    assert "GROUP BY" in out["sql"] and out["rows"] > 0


def test_bad_input_names_the_field():
    res = client.get("/api/adoption?effect=99")
    assert res.status_code == 422 and res.json()["detail"][0]["loc"][-1] == "effect"


def test_health_and_page():
    assert client.get("/health").json() == {"ok": True}
    assert "made up" in client.get("/").text
