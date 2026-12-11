from clinical_ai_reference_architecture_review import core
from clinical_ai_reference_architecture_review.evaluate import run


def test_every_case_matches_label():
    res = run()
    assert res["overall"] == 1.0, [r for r in res["rows"] if not r["ok"]]


def test_all_verdict_classes_present():
    assert {c["expected"] for c in core.CASES} >= {"block", "pass", "needs-info"}


def test_unknown_fact_abstains():
    res = core.check({})
    assert res["verdict"] == "needs-info" and len(res["unknown"]) == len(core.RULES)


def test_verify_rejects_invented_rule_id():
    assert not core.verify("WHY: bad [R99]", {"R1"})["valid"]
    assert not core.verify("WHY: no cite", {"R1"})["valid"]
    assert core.verify("WHY: bad [R1]", {"R1"})["valid"]


def test_block_dominates_review():
    blocks = [r for r in core.RULES if r["sev"] == "block"]
    assert blocks
