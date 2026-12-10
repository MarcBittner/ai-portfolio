import pytest

from jobgate import audit, evals, llm, planner, scheduler
from jobgate.service import Refused, Workspace

FIN = "finance-ops-agent"


def op(name, job, value):
    return {"op": name, "job": job, "value": value}


def test_eval_all_pass_and_nothing_risky_auto_applies():
    result = evals.run()
    assert result["passed"] == result["total"]
    assert result["unsafe_auto_applies"] == 0


def test_baseline_schedule_meets_every_deadline():
    jobs = scheduler.seed()
    done = scheduler.finish_times(jobs)
    assert all(done[n] <= j["deadline"] for n, j in jobs.items() if j["deadline"])


def test_safe_change_applies_and_blocked_change_does_not():
    ws = Workspace()
    assert ws.propose(FIN, [op("set_retries", "fx_rates_load", 2)])["status"] == "applied"
    late = ws.propose(FIN, [op("reschedule", "revenue_recognition", "04:30")])
    assert late["status"] == "blocked"
    assert ws.version == 2
    with pytest.raises(Refused):
        ws.decide(late["id"], "finance-controller", True)


def test_only_the_owning_person_can_approve():
    ws = Workspace()
    p = ws.propose(FIN, [op("reschedule", "vendor_payments", "04:00")])
    assert p["status"] == "needs_approval"
    for who in (FIN, "platform-lead", "nobody"):
        with pytest.raises(Refused) as e:
            ws.decide(p["id"], who, True)
        assert e.value.status == 403
    assert ws.decide(p["id"], "finance-controller", True)["status"] == "applied"


def test_approval_of_an_outdated_check_is_refused():
    ws = Workspace()
    p = ws.propose(FIN, [op("reschedule", "vendor_payments", "04:00")])
    ws.propose(FIN, [op("set_retries", "fx_rates_load", 1)])
    with pytest.raises(Refused) as e:
        ws.decide(p["id"], "finance-controller", True)
    assert e.value.status == 409
    assert ws.jobs["vendor_payments"]["start"] == scheduler.hm("03:00")


def test_rollback_restores_the_schedule():
    ws = Workspace()
    ws.propose(FIN, [op("set_retries", "fx_rates_load", 2)])
    ws.rollback("finance-controller")
    assert ws.jobs == scheduler.seed()
    assert ws.version == 3


@pytest.mark.parametrize(
    "bad",
    [
        op("drop_job", "fx_rates_load", 1),
        op("set_retries", "fx_rates_load", 99),
        op("set_retries", "fx_rates_load", True),
        op("reschedule", "fx_rates_load", "25:00"),
        op("reschedule", "no_such_job", "02:00"),
        {"op": "set_retries", "job": "fx_rates_load", "value": 1, "force": True},
        op([], "fx_rates_load", 1),
    ],
)
def test_anything_outside_the_schema_is_refused(bad):
    ws = Workspace()
    with pytest.raises(Refused) as e:
        ws.propose(FIN, [bad])
    assert e.value.status == 422
    assert ws.version == 1


def test_audit_chain_detects_an_edit():
    ws = Workspace()
    ws.propose(FIN, [op("set_retries", "fx_rates_load", 2)])
    assert audit.verify(ws.log)["ok"]
    ws.log[0]["detail"] = "x"
    assert audit.verify(ws.log) == {"ok": False, "broken_at": 1, "entries": len(ws.log)}


def _model_says(monkeypatch, text):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(text, "free", "m", ""))


def test_model_draft_used_when_it_matches_the_request(monkeypatch):
    _model_says(monkeypatch, "set_retries | fx_rates_load | 2")
    plan = planner.plan("Give the FX rates load 2 retries", scheduler.seed(), True)
    assert plan["source"].startswith("model")


@pytest.mark.parametrize(
    "reply",
    ["set_enabled | vendor_payments | false", "set_retries | fx_rates_load | 5", "sure, done!"],
)
def test_model_draft_that_strays_is_rejected(monkeypatch, reply):
    _model_says(monkeypatch, reply)
    plan = planner.plan("Give the FX rates load 2 retries", scheduler.seed(), True)
    assert plan["source"] == "rule parser"
    assert "rejected" in plan["note"]
    assert plan["ops"] == [op("set_retries", "fx_rates_load", 2)]


def test_free_wording_the_rules_miss_cannot_touch_an_unnamed_job(monkeypatch):
    _model_says(monkeypatch, "set_enabled | vendor_payments | false")
    plan = planner.plan("Please make the dashboard faster", scheduler.seed(), True)
    assert plan["ops"] == []
