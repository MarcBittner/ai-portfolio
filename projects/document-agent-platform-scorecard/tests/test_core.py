from docplatform import note
from docplatform.evaluate import evaluate
from docplatform.pipeline import simulate
from docplatform.scorecard import after_fix, diagnose, slo_table, summary


def slo(hour, key):
    return next(s for s in slo_table(hour) if s["id"] == key)


def test_healthy_hour_meets_every_objective():
    hour = simulate("healthy")
    assert all(s["state"] == "ok" for s in slo_table(hour))
    assert diagnose(hour)["fix"] is None


def test_bad_release_burns_cost_without_errors():
    hour = simulate("bad_release")
    assert slo(hour, "cost")["state"] == "breach"
    assert slo(hour, "success")["state"] == "ok"
    assert diagnose(hour)["cause"] == "bad_release"


def test_idempotency_key_removes_duplicate_rows_and_inflated_savings():
    before, after, _ = after_fix("duplicate_writes")
    assert before.savings_reported > before.savings_true
    assert summary(after)["duplicate_rows"] == 0
    assert after.savings_reported == after.savings_true


def test_scaling_workers_drains_the_backlog():
    before, after, _ = after_fix("backlog")
    assert after.minutes[-1]["queue"] <= before.minutes[-1]["queue"]
    assert slo(after, "freshness")["burn"] < slo(before, "freshness")["burn"]


def test_simulation_is_reproducible():
    assert summary(simulate("backlog")) == summary(simulate("backlog"))


def test_note_rejects_invented_numbers_and_evidence():
    d = diagnose(simulate("bad_release"))
    assert note.check("Release v8 raised cost [E1].", d) is None
    assert "number" in note.check("Cost rose 900 percent [E2].", d)
    assert "does not exist" in note.check("Cost rose [E9].", d)
    assert "no evidence" in note.check("Cost rose.", d)
    assert note.check(note.template(d), d) is None


def test_eval_gate_passes():
    assert evaluate()["gate"] == "pass"
