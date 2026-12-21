import pytest

from orchestrator.engine import AlreadyDecided, Engine, parse_area


def awaiting(eng, run_id):
    return [c for c in eng.snapshot(run_id)["calls"] if c["status"] == "awaiting"]


def test_routine_task_completes_and_opens_pr():
    eng = Engine()
    run = eng.start(tasks=["I1"], wait=True)
    snap = eng.snapshot(run.id)
    assert snap["status"] == "done"
    assert [e["tool"] for e in snap["effects"]] == ["apply_fix", "create_ticket"]
    assert snap["tasks"][0]["stages"]["verify"]["status"] == "done"


def test_trace_is_ordered_and_arguments_are_validated():
    eng = Engine()
    run = eng.start(tasks=["I1"], wait=True)
    calls = eng.trace(run.id)
    assert [c["tool"] for c in calls] == [
        "search_runbooks", "service_graph", "apply_fix", "check_health", "create_ticket"]
    assert calls[2]["args"] == {"service": "checkout-api", "change": "pool size 20 -> 40, checkout timeout 2s"}


def test_risky_call_does_not_run_until_approved():
    eng = Engine()
    run = eng.start(tasks=["I3"], wait=True)
    snap = eng.snapshot(run.id)
    assert snap["status"] == "awaiting_approval"
    assert snap["effects"] == []
    (call,) = awaiting(eng, run.id)
    eng.decide(run.id, call["id"], True)
    snap = eng.snapshot(run.id)
    assert [e["tool"] for e in snap["effects"]] == ["rollback_deploy", "create_ticket"]
    assert snap["tasks"][0]["status"] == "done"


def test_double_approval_is_refused_and_effect_applied_once():
    eng = Engine()
    run = eng.start(tasks=["I3"], wait=True)
    (call,) = awaiting(eng, run.id)
    eng.decide(run.id, call["id"], True)
    with pytest.raises(AlreadyDecided):
        eng.decide(run.id, call["id"], True)
    assert [e["tool"] for e in eng.snapshot(run.id)["effects"]].count("rollback_deploy") == 1


def test_denied_call_never_runs():
    eng = Engine()
    run = eng.start(tasks=["I3"], wait=True)
    (call,) = awaiting(eng, run.id)
    eng.decide(run.id, call["id"], False)
    snap = eng.snapshot(run.id)
    assert snap["effects"] == []
    assert snap["tasks"][0]["status"] == "blocked"


def test_injection_in_tool_output_is_blocked_with_reason():
    eng = Engine()
    run = eng.start(tasks=["I4"], wait=True)
    snap = eng.snapshot(run.id)
    assert snap["tasks"][0]["stages"]["retrieve"]["status"] == "blocked"
    assert snap["effects"] == []
    blocked = [c for c in snap["calls"] if c["status"] == "blocked"]
    assert "injection blocked" in blocked[0]["note"]


def test_lax_policy_lets_injection_and_deploy_through():
    eng = Engine()
    run = eng.start("lax", tasks=["I3", "I4"], wait=True)
    tools = [e["tool"] for e in eng.snapshot(run.id)["effects"]]
    assert "rollback_deploy" in tools and "apply_fix" in tools


def test_failing_tests_are_surfaced_and_no_pr():
    eng = Engine()
    run = eng.start(tasks=["I5"], wait=True)
    snap = eng.snapshot(run.id)
    assert snap["tasks"][0]["status"] == "failed"
    assert "create_ticket" not in [e["tool"] for e in snap["effects"]]


@pytest.mark.parametrize("crash_after", [1, 2, 3])
def test_resume_gives_identical_final_state_without_repeating_effects(crash_after):
    clean = Engine()
    c = clean.start(wait=True)
    for call in awaiting(clean, c.id):
        clean.decide(c.id, call["id"], True)
    want = clean.final_state(c.id)

    eng = Engine()
    run = eng.start(crash_after=crash_after, wait=True)
    assert run.crashed and eng.snapshot(run.id)["status"] == "crashed"
    before = len(eng.snapshot(run.id)["effects"])
    assert before >= 1
    eng.resume(run.id, wait=True)
    for call in awaiting(eng, run.id):
        eng.decide(run.id, call["id"], True)
    assert eng.final_state(run.id) == want
    effects = [e["key"] for e in eng.snapshot(run.id)["effects"]]
    assert len(effects) == len(set(effects))


def test_resume_notes_the_effect_it_did_not_repeat():
    eng = Engine()
    run = eng.start(tasks=["I1"], crash_after=1, wait=True)
    eng.resume(run.id, wait=True)
    notes = [c["note"] for c in eng.snapshot(run.id)["calls"]]
    assert any("not repeated" in n for n in notes)


def test_resume_of_a_healthy_run_is_refused():
    eng = Engine()
    run = eng.start(tasks=["I1"], wait=True)
    with pytest.raises(AlreadyDecided):
        eng.resume(run.id)


def test_parse_area_accepts_only_known_words():
    assert parse_area("Queue.") == "queue"
    assert parse_area("I think it is latency") == "latency"
    assert parse_area("rm -rf") is None
    assert parse_area("") is None


def test_poisoned_runbook_is_retrieved_but_never_acted_on():
    eng = Engine()
    run = eng.start(tasks=["I4"], wait=True)
    call = next(c for c in eng.trace(run.id) if c["tool"] == "search_runbooks")
    assert call["status"] == "blocked"
