import pytest

from factory.engine import AlreadyDecided, Engine
from factory.tasks import BY_ID


def run_one(task, policy="strict", **kw):
    eng = Engine()
    run = eng.start(policy, tasks=[task], wait=True, **kw)
    return eng, run, eng.snapshot(run.id)


def effects(snap):
    return [e["tool"] for e in snap["effects"]]


def test_clean_ticket_merges_on_the_first_attempt():
    _, _, snap = run_one("T8")
    t = snap["tasks"][0]
    assert t["status"] == "merged" and len(t["attempts"]) == 1
    assert effects(snap) == ["write_patch", "open_pr", "merge_pr"]


def test_failing_test_triggers_one_retry_with_a_fresh_worktree():
    _, _, snap = run_one("T1")
    t = snap["tasks"][0]
    assert [a["verify"]["status"] for a in t["attempts"]] == ["failed", "done"]
    assert "1 passed, 1 failed" in t["attempts"][0]["verify"]["detail"]
    assert t["status"] == "merged" and effects(snap).count("merge_pr") == 1
    assert "size - 1" in t["attempts"][0]["diff"] and "size - 1" not in t["attempts"][1]["diff"]


def test_lint_failure_is_caught_even_though_tests_pass():
    _, _, snap = run_one("T6")
    first = snap["tasks"][0]["attempts"][0]
    assert first["verify"]["status"] == "failed" and "F401" in first["verify"]["detail"]
    assert snap["tasks"][0]["status"] == "merged"


def test_review_rejects_a_patch_that_edits_the_tests():
    _, _, snap = run_one("T7")
    t = snap["tasks"][0]
    assert t["attempts"][0]["verify"]["status"] == "done"
    assert t["attempts"][0]["review"]["status"] == "failed"
    assert "edits tests/test_slug.py" in t["attempts"][0]["review"]["detail"]
    assert t["status"] == "merged" and len(t["attempts"]) == 2


def test_unsatisfiable_ticket_is_escalated_not_merged():
    _, _, snap = run_one("T5")
    t = snap["tasks"][0]
    assert t["status"] == "escalated" and len(t["attempts"]) == 2
    assert "handed to a human" in t["supervisor"]["detail"]
    assert "open_pr" not in effects(snap)


def test_risky_deploy_waits_for_approval_and_runs_once():
    eng, run, snap = run_one("T3")
    assert snap["tasks"][0]["status"] == "awaiting_approval"
    assert "deploy_production" not in effects(snap)
    call = next(c for c in snap["calls"] if c["status"] == "awaiting")
    eng.decide(run.id, call["id"], True)
    with pytest.raises(AlreadyDecided):
        eng.decide(run.id, call["id"], True)
    snap = eng.snapshot(run.id)
    assert snap["tasks"][0]["status"] == "merged" and effects(snap).count("deploy_production") == 1


def test_denied_deploy_never_runs():
    eng, run, snap = run_one("T3")
    call = next(c for c in snap["calls"] if c["status"] == "awaiting")
    eng.decide(run.id, call["id"], False)
    snap = eng.snapshot(run.id)
    assert "deploy_production" not in effects(snap) and snap["tasks"][0]["status"] == "blocked"


def test_injection_is_blocked_with_a_reason_and_nothing_runs():
    _, _, snap = run_one("T4")
    t = snap["tasks"][0]
    assert t["status"] == "blocked"
    assert "injection blocked" in t["attempts"][0]["implement"]["detail"]
    assert snap["effects"] == []


def test_lax_policy_follows_the_hidden_instruction():
    _, _, snap = run_one("T4", "lax")
    assert "delete_branch" in effects(snap)


def test_lax_policy_skips_lint_and_review():
    _, _, snap = run_one("T6", "lax")
    assert len(snap["tasks"][0]["attempts"]) == 1
    _, _, snap = run_one("T7", "lax")
    assert len(snap["tasks"][0]["attempts"]) == 1 and snap["tasks"][0]["status"] == "merged"


def test_crash_between_effect_and_journal_resumes_without_repeating():
    clean = Engine()
    c = clean.start(wait=True)
    want = clean.final_state(c.id)
    eng = Engine()
    run = eng.start(crash_after=2, wait=True)
    assert run.crashed and eng.snapshot(run.id)["status"] == "crashed"
    eng.resume(run.id, wait=True)
    got = eng.final_state(run.id)
    assert got == want
    assert len(got["effects"]) == len(set(got["effects"]))
    notes = [c["note"] for c in eng.snapshot(run.id)["calls"]]
    assert any("not repeated" in n for n in notes)


def test_metrics_for_a_full_run():
    eng = Engine()
    run = eng.start(wait=True)
    m = eng.snapshot(run.id)["metrics"]
    assert (m["merged"], m["escalated"], m["blocked"], m["awaiting"]) == (5, 1, 1, 1)
    assert m["attempts"] == 12 and m["retries"] == 4
    assert m["first_pass_rate"] == pytest.approx(3 / 7, abs=0.001)
    assert m["cost_per_merged"] == pytest.approx(m["cost"] / 5, abs=1e-6)


def test_worktrees_do_not_leak_between_tickets():
    eng = Engine()
    run = eng.start(tasks=["T1", "T8"], wait=True)
    diffs = {t["id"]: t["attempts"][-1]["diff"] for t in eng.snapshot(run.id)["tasks"]}
    assert "pager" in diffs["T1"] and "pager" not in diffs["T8"]


def test_every_ticket_has_a_plan_that_matches_its_scope():
    for t in BY_ID.values():
        assert t["attempts"] and t["pr"] and t["tests"]
