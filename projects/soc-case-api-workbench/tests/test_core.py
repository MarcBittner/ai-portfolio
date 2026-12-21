from socapi import contract, feedback, review
from socapi.api import BASELINE
from socapi.data import CHANGES, NOTES


def test_keyword_reader_labels_each_note():
    labels = {i: feedback.keyword_label(t) for i, _, t in NOTES}
    assert labels["N1"] == "duplicate-noise" and labels["N7"] == "evidence-export" and labels["N8"] == "other"


def test_ranking_counts_customers_not_notes():
    rows = [{"id": i, "customer": c, "text": t, "label": feedback.keyword_label(t)} for i, c, t in NOTES]
    top = feedback.rank(rows)[0]
    assert top["theme"] == "duplicate-noise" and top["customers"] == ["Harbor Bank", "Lumen Health", "Northline Retail"] and top["score"] == 9


def test_change_verdicts():
    out = {c["id"]: contract.check(BASELINE, c["id"]) for c in CHANGES}
    assert not out["c1"]["breaking"]
    assert out["c2"]["breaking"] and "analyst web app" in out["c2"]["affected"]
    assert out["c3"]["breaking"] and out["c3"]["affected"] == ["analyst web app"]
    assert out["c4"]["breaking"] and "nightly report job" in out["c4"]["affected"]


def test_checks_gate_the_diffs():
    gates = {r: review.review(r)["gate"] for r in ("d1", "d2", "d3")}
    assert gates == {"d1": "OK to hand to a reviewer", "d2": "BLOCKED", "d3": "BLOCKED"}
    failed = {c["id"] for c in review.review("d3")["checks"] if not c["ok"]}
    assert failed == {"A1", "R1"}
    assert {c["id"] for c in review.review("d2")["checks"] if not c["ok"]} == {"T1", "X1"}


def test_model_comment_that_approves_a_failing_change_is_rejected():
    checks = review.run_checks(review.REVIEWS[1]["diff"])
    assert not review.comment_ok("LGTM, safe to merge.", checks)
    assert not review.comment_ok("T1 and X1 fail; also Z9.", checks)
    assert not review.comment_ok("T1 and X1 fail, A1 passes.", checks)
    assert review.comment_ok("T1 and X1 fail: add tenant scoping and a test.", checks)
