import pytest

from flyerdesk import llm, reviews
from flyerdesk.data import FLYERS, flyer_text
from flyerdesk.evaluate import evaluate
from flyerdesk.rules import check_document


def _income():
    return reviews.create("income", flyer_text("income"))


def _fix_all(review):
    for c in review["claims"]:
        if c["findings"]:
            reviews.decide(review["id"], c["n"], "rewrite", "Ana", c["suggestion"])


def test_each_flag_cites_a_rule_and_the_words():
    flagged = {c["n"]: [f["rule"] for f in c["findings"]] for c in check_document(flyer_text("income"))}
    assert flagged == {0: ["SUPERLATIVE"], 1: ["GUARANTEE"], 2: ["NET", "PERIODS"], 3: ["TESTIMONIAL"],
                       4: ["SAFETY"], 5: [], 6: []}


@pytest.mark.parametrize("key", list(FLYERS))
def test_every_sample_can_be_fixed_and_approved(key):
    review = reviews.create(key, flyer_text(key))
    _fix_all(review)
    assert reviews.approve(review["id"], "Ana")["status"] == "approved"


def test_sign_off_blocked_while_open_and_logged():
    review = _income()
    with pytest.raises(reviews.Refused, match="Claims still open: 1, 2, 3, 4, 5"):
        reviews.approve(review["id"], "Ana")
    assert review["audit"][-1]["action"] == "sign-off refused"


def test_hard_rule_cannot_be_waived_and_waiver_needs_reason():
    review = _income()
    with pytest.raises(reviews.Refused, match="cannot be waived"):
        reviews.decide(review["id"], 1, "waive", "Ana", reason="The client insists on this wording.")
    with pytest.raises(reviews.Refused, match="written reason"):
        reviews.decide(review["id"], 0, "waive", "Ana", reason="ok")
    reviews.decide(review["id"], 0, "waive", "Ana", reason="Dated third-party ranking is on file.")


def test_waived_flag_does_not_block_approval():
    review = _income()
    reviews.decide(review["id"], 0, "waive", "Ana", reason="Dated third-party ranking is on file.")
    for c in review["claims"][1:]:
        if c["findings"]:
            reviews.decide(review["id"], c["n"], "rewrite", "Ana", c["suggestion"])
    assert reviews.approve(review["id"], "Ana")["status"] == "approved"


def test_bad_rewrite_refused():
    review = _income()
    with pytest.raises(reviews.Refused, match="No promised results"):
        reviews.decide(review["id"], 1, "rewrite", "Ana", "Payments are guaranteed.")


def test_removing_one_claim_can_break_another_and_sign_off_catches_it():
    review = reviews.create("t", "We are the best fund, and you can lose money.\nIt is a safe choice.")
    assert review["claims"][1]["findings"] == []
    reviews.decide(review["id"], 0, "remove", "Ana")
    with pytest.raises(reviews.Refused, match="Safety claims name the risk"):
        reviews.approve(review["id"], "Ana")


def test_audit_chain_detects_an_edit():
    review = _income()
    assert reviews.verify_audit(review["audit"])
    review["audit"][1]["detail"] = "nothing to see"
    assert not reviews.verify_audit(review["audit"])


def test_model_wording_is_judged_by_the_same_checks():
    review = _income()
    assert llm.judge(review, 1, "Payments are guaranteed.")
    assert llm.judge(review, 1, "The fund aims to pay 9% every month.") == ["invents a number: 9"]
    assert llm.judge(review, 1, "The fund aims to pay investors every month.") == []


def test_eval_gate_passes_and_reports_misses():
    out = evaluate()
    assert out["passed"]
    assert sum(len(r["misses"]) for r in out["rows"]) == 2
