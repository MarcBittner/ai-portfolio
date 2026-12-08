from notif_agent import agent, evaluate, skills


def test_eval_passes_and_reports_every_class():
    rep = evaluate.run()
    assert rep["passed"]
    assert set(rep["per_scenario"]) == {"bad-deploy", "provider-degradation", "postgres-saturation",
                                        "queue-backlog", "noisy-tenant", "terraform-drift",
                                        "false-alarm"}


def test_eval_can_fail(monkeypatch):
    monkeypatch.setitem(agent.DIM_CAUSE, "build_sha", "db_saturation")
    rep = evaluate.run(range(2))
    assert not rep["passed"]
    assert rep["per_scenario"]["bad-deploy"]["cause"] < 1.0


def test_thresholds_come_from_the_skill(monkeypatch):
    monkeypatch.setitem(skills.load()["alert-triage"], "confirm_ratio_error_rate", 99.0)
    inv = agent.investigate("bad-deploy", 0)
    assert inv["conclusion"]["verdict"] == "no_action"


def test_skill_search_prefers_the_matching_runbook():
    top = skills.search("error_rate build_sha rollback bad deploy")[0]
    assert top["skill"] == "bad-deploy"
    assert skills.search("zzzz qqqq") == []
