from edge_agent import agent, evaluate, skills


def test_eval_passes_and_reports_every_class():
    rep = evaluate.run()
    assert rep["passed"]
    assert set(rep["per_scenario"]) == {"bad-rule-push", "pop-saturation", "origin-failure",
                                        "noisy-tenant", "cert-expiry", "false-alarm"}


def test_eval_can_fail(monkeypatch):
    monkeypatch.setitem(agent.DIM_CAUSE, "rule_version", "pop_saturation")
    rep = evaluate.run(range(2))
    assert not rep["passed"]
    assert rep["per_scenario"]["bad-rule-push"]["cause"] < 1.0


def test_thresholds_come_from_the_skill(monkeypatch):
    monkeypatch.setitem(skills.load()["alert-triage"], "confirm_ratio_error_rate", 99.0)
    inv = agent.investigate("bad-rule-push", 0)
    assert inv["conclusion"]["verdict"] == "no_action"


def test_skill_search_prefers_the_matching_runbook():
    top = skills.search("error_rate rule_version pin rules bad rule push")[0]
    assert top["skill"] == "bad-rule-push"
    assert skills.search("zzzz qqqq") == []
