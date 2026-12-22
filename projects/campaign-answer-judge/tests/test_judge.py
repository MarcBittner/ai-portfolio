from fastapi.testclient import TestClient

from answerjudge import report
from answerjudge.app import app
from answerjudge.world import AUDIENCES, ISSUES, eval_set, retrieve, truth, write


def test_retrieval_filters():
    rows = retrieve("Which message on drug prices moves rural voters most?", "rural voters", 12, True, True)
    assert rows and all(r["wave"] == 2 and r["audience"] == "rural voters" for r in rows)


def test_truth_flags_an_outdated_source():
    stale = [a for a in eval_set("a") if a["source"]["wave"] == 1 and a["named"] == a["source"]["audience"]]
    assert stale and any(not truth(a)["accurate"] for a in stale)


def test_strict_current_context_beats_loose_context():
    pairs = [(i, a) for i in ISSUES for a in AUDIENCES]

    def good(config):
        return sum(all(truth(write("a", i, a, 0, config)).values()) for i, a in pairs)

    assert good((3, True, True, True)) > good((6, False, False, False)) + 10


def test_judge_passes_on_model_a_fails_on_b_and_recovers_with_labels():
    assert report.agreement("a", 0, ())["trusted"]
    drifted = report.agreement("b", 0, ())
    assert not drifted["trusted"]
    fixed = report.agreement("b", 80, ())
    assert fixed["trusted"]
    assert all(f["kappa"] > d["kappa"] for f, d in zip(fixed["lines"], drifted["lines"]))


def test_labelled_answer_leaves_the_held_out_set():
    target = report.held_out("a", ())[0]["id"]
    mine = ((target, False, False, False),)
    assert target not in {a["id"] for a in report.held_out("a", mine)}


def test_search_improves_rater_pass_rate():
    found = report.search("a", 0, ())
    assert len(found["rows"]) == 24
    assert found["best"]["held_raters"] > found["start"]["held_raters"] + 0.3


def test_api():
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert "judge model" in client.get("/").text
        assert client.post("/api/agreement", json={"writer": "b"}).json()["trusted"] is False
        assert client.post("/api/answers", json={}).json()[0]["judge"]
        assert client.post("/api/agreement", json={"b_labels": 7}).status_code == 422
