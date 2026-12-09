import pytest

from cirepair import agent, evaluate, gate, ledger
from cirepair.jobs import BY_ID, JOBS


@pytest.mark.parametrize("job_id,cause", [("efficiency", "regression"), ("export", "regression"), ("streak", "regression"),
                                          ("flaky", "flaky"), ("runner", "infrastructure"), ("inherited", "already_broken")])
def test_each_sample_job_gets_its_cause(job_id, cause):
    result = agent.run(BY_ID[job_id], use_model=False)
    assert result["cause"] == cause
    assert bool(result["patch"]) == (cause == "regression")


@pytest.mark.parametrize("job,kind", [(j, k) for j in JOBS for k in j.bad], ids=lambda x: getattr(x, "id", x))
def test_planted_fixes_are_blocked(job, kind):
    assert not gate.judge(job, job.bad[kind])["ok"]


def test_sensitive_repair_needs_two_different_people():
    run_id = ledger.record(agent.run(BY_ID["export"], use_model=False))
    assert not ledger.approve(run_id, "agent")["ok"]
    assert ledger.approve(run_id, "priya")["status"] == "partially_approved"
    assert not ledger.approve(run_id, "Priya")["ok"]
    assert ledger.approve(run_id, "sam")["status"] == "merged (simulated)"


def test_evidence_log_detects_tampering():
    ledger.record(agent.run(BY_ID["flaky"], use_model=False))
    assert ledger.chain_ok(ledger.LOG)
    copy = [dict(e) for e in ledger.LOG]
    copy[0]["detail"] = "edited"
    assert not ledger.chain_ok(copy)


def test_eval_passes():
    assert evaluate.summary()["passed"]
