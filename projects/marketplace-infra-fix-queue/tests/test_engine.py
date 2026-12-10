import pytest

from fixqueue import engine, evals
from fixqueue.estate import sample


def test_every_fix_is_found_and_repairable():
    estate = sample()
    assert len(engine.findings(estate, "normal")) == len(engine.FIXES)
    pending = list(engine.FIXES)
    while pending:
        fix = next(f for f in pending if not any(engine.BY_ID[n].broken(estate) for n in f.needs))
        engine.apply(estate, fix.id)
        pending.remove(fix)
    assert engine.findings(estate, "peak") == []


def test_peak_season_changes_the_plan():
    estate = sample()
    normal = [f["id"] for f in engine.plan(estate, "normal", 10)]
    peak = [f["id"] for f in engine.plan(estate, "peak", 10)]
    assert len(normal) == 5
    assert normal != peak
    assert engine.totals(estate, "peak")["risk"] > engine.totals(estate, "normal")["risk"]


def test_rollback_waits_for_the_alarm():
    estate = sample()
    with pytest.raises(engine.PlanError) as err:
        engine.apply(estate, "deploy-rollback")
    assert err.value.status == 409
    engine.apply(estate, "booking-alarm")
    engine.apply(estate, "deploy-rollback")


def test_removing_the_standby_is_refused():
    estate = sample()
    engine.apply(estate, "db-standby")
    verdict = engine.judge_cut("drop-standby", estate, "normal")
    assert not verdict["allowed"] and verdict["adds_risk"] > verdict["saves"]


def test_eval_gate():
    assert all(r["passed"] == r["total"] for r in evals.run())
