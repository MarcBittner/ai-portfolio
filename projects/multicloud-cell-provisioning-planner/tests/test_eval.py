from cellplan import evaluate
from cellplan.data import Scenario


def test_eval_passes_its_floors():
    res = evaluate.run()
    assert res["passed"], res["metrics"]
    assert all(s["match"] for s in res["scenarios"].values())


def test_eval_fails_when_an_answer_key_is_wrong(monkeypatch):
    broken = dict(evaluate.SCENARIOS)
    broken["release-2026-12"] = Scenario("release-2026-12", "t", "b", True, frozenset({"BLAST_RADIUS:aws-use1-a"}))
    monkeypatch.setattr(evaluate, "SCENARIOS", broken)
    res = evaluate.run()
    assert not res["passed"] and not res["scenarios"]["release-2026-12"]["match"]


def test_eval_fails_when_the_control_is_given_a_fault(monkeypatch):
    broken = dict(evaluate.SCENARIOS)
    broken["capacity-nudge"] = Scenario("capacity-nudge", "t", "b", True, frozenset({"UPGRADE_SKEW:aws-use1-stg"}))
    monkeypatch.setattr(evaluate, "SCENARIOS", broken)
    assert not evaluate.run()["passed"]
