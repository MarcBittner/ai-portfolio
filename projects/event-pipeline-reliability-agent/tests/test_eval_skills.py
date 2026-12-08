from pipewatch import agent, evaluate, skills
from pipewatch.events import SCENARIOS


def test_eval_passes_and_reports_every_class():
    rep = evaluate.run()
    assert rep["passed"]
    assert set(rep["per_scenario"]) == set(SCENARIOS)


def test_eval_can_fail(monkeypatch):
    monkeypatch.setitem(agent.DIM_CAUSE, "producer_version", "ingest_saturation")
    rep = evaluate.run(range(2))
    assert not rep["passed"]
    assert rep["per_scenario"]["schema-regression"]["cause"] < 1.0


def test_thresholds_come_from_the_skill(monkeypatch):
    monkeypatch.setitem(skills.load()["alert-triage"], "confirm_ratio_rate", 99.0)
    inv = agent.investigate("schema-regression", 0)
    assert inv["conclusion"]["verdict"] == "no_action"


def test_skill_search_prefers_the_matching_runbook():
    top = skills.search("drop_rate producer_version bad_release dead-letter schema")[0]
    assert top["skill"] == "schema-regression"
    assert skills.search("zzzz qqqq") == []
