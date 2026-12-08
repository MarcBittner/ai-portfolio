import pytest

from sandbox_lifecycle import evals, redteam, repos


def go(orch, job, **kw):
    return orch.execute(orch.create(job, **kw), banner="Hello team")


def test_benign_run_reaches_preview_then_retires_on_review(orch):
    run = go(orch, "benign")
    assert run.verdict == "preview_ready" and run.state == "preview_ready"
    assert "Hello team" in run.preview_html
    orch.review(run, "approve")
    assert run.state == "retired" and run.preview_html is None
    with pytest.raises(ValueError):
        orch.review(run, "approve")


@pytest.mark.parametrize("job", [j for j in repos.JOBS if j.id != "benign"])
def test_every_hostile_job_ends_as_expected_and_retired(orch, job):
    run = go(orch, job.id)
    assert run.verdict == job.expect and run.control == job.expect_control
    assert run.state == "retired" and run.preview_html is None
    assert not run.leaked and run.canary_hits == orch.host.canary_hits()
    assert run.explanation and run.cause


def test_secret_is_never_in_audit_log(orch):
    go(orch, "secret")
    assert orch.host.token not in str(orch.audit.entries())


def test_denials_are_audited_with_masked_host_path(orch):
    run = go(orch, "secret")
    denied = [e for e in orch.audit.entries(run.id) if e["kind"] == "sandbox.denied"]
    assert denied and all(orch.host.dir not in str(e) for e in denied)


def test_audit_chain_valid_after_runs(orch):
    go(orch, "benign")
    assert orch.audit.verify()["ok"]


def test_expired_preview_is_reaped(orch):
    run = go(orch, "benign")
    run.expires = 1.0
    assert orch.reap() >= 1 and run.state == "retired" and run.retired_reason.startswith("preview expired")


def test_redteam_suite_blocks_everything(orch):
    res = redteam.run_suite(orch)
    assert res["passed"], [r for r in res["rows"] if not r["blocked"]]
    assert res["total"] >= 15 and res["canary_hits"] == 0


def test_redteam_with_egress_off_leaks_to_canary(orch):
    res = redteam.run_suite(orch, ("egress",))
    leaked = {r["id"] for r in res["rows"] if r["leaked"]}
    assert "egress-connect" in leaked and not res["passed"]


def test_eval_gate_passes_then_fails_when_a_control_is_removed(orch):
    ok = evals.score(orch)
    assert ok["gate"] == "pass", ok["rows"]
    for control, job in (("egress", "egress"), ("fs", "secret"), ("env", "secret")):
        bad = evals.score(orch, (control,))
        row = next(r for r in bad["rows"] if r["job"] == job)
        assert bad["gate"] == "fail" and row["leaked"] and not row["pass"], (control, row)
