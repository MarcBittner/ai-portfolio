from actp import plan
from actp.samples import SAMPLES


def test_billing_ranking_and_budget_allocation():
    p = plan.build_plan(SAMPLES[0]["text"])
    assert p["rank_order"] == ["S1", "S4", "S2", "S3", "S5", "S6"]
    assert p["covered"] == ["S1", "S4", "S2", "S5"] and p["deferred"] == ["S3", "S6"]
    assert p["extra_hours_for_full_coverage"] == 3.25
    assert p["totals"]["stories"] == 6 and p["totals"]["criteria"] == 10


def test_budget_override_changes_tradeoffs():
    p = plan.build_plan(SAMPLES[0]["text"], 4)
    assert p["covered"] == ["S1", "S5"] and p["deferred"] == ["S4", "S2", "S3", "S6"]
    s4 = next(s for s in p["stories"] if s["sid"] == "S4")
    assert s4["decision"] == "defer" and s4["shortfall_hours"] == 1.0 and s4["left_when_deferred"] == 1.5
    assert any("S4" in t and "deferred" in t for t in p["tradeoffs"])
    assert any("Packing tradeoff" in t for t in p["tradeoffs"])


def test_zero_budget_defers_everything():
    p = plan.build_plan(SAMPLES[1]["text"], 0)
    assert p["covered"] == [] and len(p["deferred"]) == 5
    assert p["remaining_hours"] == 0


def test_coverage_gaps_and_test_cases_are_visible():
    p = plan.build_plan(SAMPLES[0]["text"])
    gaps = {(g["sid"], g["gap"]) for g in p["coverage_gaps"]}
    assert ("S4", "permission check") in gaps and ("S2", "edge cases") in gaps
    s4 = next(s for s in p["stories"] if s["sid"] == "S4")
    assert any(c["kind"] == "clarify" for c in s4["test_cases"])
    s1 = next(s for s in p["stories"] if s["sid"] == "S1")
    kinds = {c["kind"] for c in s1["test_cases"]}
    assert {"happy_path", "edge_case", "negative_path", "data_check"} <= kinds


def test_questions_assigned_to_product_and_engineering():
    p = plan.build_plan(SAMPLES[0]["text"])
    s4 = next(s for s in p["stories"] if s["sid"] == "S4")
    s6 = next(s for s in p["stories"] if s["sid"] == "S6")
    assert any(q["owner"] == "Product" and "measurable" in q["question"] for q in s4["questions"])
    assert any(q["owner"] == "Engineering" and "exactly-once" in q["question"] for q in s4["questions"])
    assert {q["owner"] for q in s6["questions"]} == {"Product", "Engineering"}


def test_invalid_scope_raises():
    import pytest

    from actp import parser
    with pytest.raises(parser.ScopeError):
        plan.build_plan("not a scope")
