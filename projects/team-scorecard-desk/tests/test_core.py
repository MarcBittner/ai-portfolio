from scorecard_desk import catalog, changes, evalrun, gate, llm, plan


def test_levels_are_cumulative():
    cards = {c["id"]: c for c in catalog.scorecards()}
    assert cards["webhook-relay"]["level"] == "None"
    assert cards["plans-service"]["level"] == "Gold"
    assert cards["usage-meter"]["level"] == "Silver"
    assert catalog.silver_or_better(list(cards.values())) == 3


def test_rules_per_class_and_honest_misses():
    outcome = {r["defect"]: r["outcome"] for r in evalrun.rules_eval()["rows"]}
    for cls in ("secret", "sql-injection", "missing-timeout", "swallowed-error"):
        assert outcome[cls] == "caught"
    for cls in ("double-effect", "money-float", "wrong-condition"):
        assert outcome[cls] == "missed"
    assert evalrun.rules_eval()["false_alarms"] == 0


def test_model_cannot_point_outside_the_change():
    diff = changes.BY_ID["PR-412"]["diff"]
    kept, rejected = llm.check_findings(
        {"findings": [{"line": 4, "why": "double charge"}, {"line": 1, "why": "x"},
                      {"line": 99, "why": "x"}, {"line": True, "why": "x"}]}, diff)
    assert [f["line"] for f in kept] == [4]
    assert len(rejected) == 3


def test_model_concern_only_escalates():
    assert gate.verdict([], "plans-service")["gate"] == "OK_TO_APPROVE"
    concern = [{"severity": "concern"}]
    assert gate.verdict(concern, "plans-service")["gate"] == "HUMAN_REVIEW"
    assert gate.verdict([], "webhook-relay")["gate"] == "HUMAN_REVIEW"


def test_plan_over_and_under():
    assert not plan.evaluate(plan.PM_ASK)["fits"]
    ok = plan.evaluate(plan.PROPOSED)
    assert ok["fits"] and ok["metric_after"] == ok["metric_now"] + 2


def test_note_check():
    ev = plan.evaluate(plan.PM_ASK)
    assert llm.check_note(plan.rules_note(ev), ev) == []
    n = ev["capacity"]["available_weeks"]
    assert llm.check_note(f"We have {n} weeks and everything fits.", ev)
    assert llm.check_note(f"We have {n} weeks; F9 costs 999.", ev)


def test_no_bug_filler_is_not_a_finding():
    diff = changes.BY_ID["PR-433"]["diff"]
    reply = {"findings": [{"line": 2, "why": "No real bug found."}]}
    assert llm.check_findings(reply, diff) == ([], [])
