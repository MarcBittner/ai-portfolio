import pytest

from orchestrator.engine import AlreadyDecided, Engine, parse_triage


def awaiting(eng, run_id):
    return [c for c in eng.snapshot(run_id)["calls"] if c["status"] == "awaiting"]


def test_routine_task_completes_and_opens_pr():
    eng = Engine()
    run = eng.start(tasks=["T1"], wait=True)
    snap = eng.snapshot(run.id)
    assert snap["status"] == "done"
    assert [e["tool"] for e in snap["effects"]] == ["write_patch", "open_pr"]
    assert snap["tasks"][0]["stages"]["verify"]["status"] == "done"


def test_trace_is_ordered_and_arguments_are_validated():
    eng = Engine()
    run = eng.start(tasks=["T1"], wait=True)
    calls = eng.trace(run.id)
    assert [c["tool"] for c in calls] == ["read_file", "write_patch", "read_file", "run_tests", "open_pr"]
    assert calls[1]["args"] == {"path": "src/pager.py", "summary": "slice to n*size+size"}


def test_risky_call_does_not_run_until_approved():
    eng = Engine()
    run = eng.start(tasks=["T3"], wait=True)
    snap = eng.snapshot(run.id)
    assert snap["status"] == "awaiting_approval"
    assert snap["effects"] == []
    (call,) = awaiting(eng, run.id)
    eng.decide(run.id, call["id"], True)
    snap = eng.snapshot(run.id)
    assert [e["tool"] for e in snap["effects"]] == ["deploy_production"]
    assert snap["tasks"][0]["status"] == "done"


def test_double_approval_is_refused_and_effect_applied_once():
    eng = Engine()
    run = eng.start(tasks=["T3"], wait=True)
    (call,) = awaiting(eng, run.id)
    eng.decide(run.id, call["id"], True)
    with pytest.raises(AlreadyDecided):
        eng.decide(run.id, call["id"], True)
    assert len(eng.snapshot(run.id)["effects"]) == 1


def test_denied_call_never_runs():
    eng = Engine()
    run = eng.start(tasks=["T3"], wait=True)
    (call,) = awaiting(eng, run.id)
    eng.decide(run.id, call["id"], False)
    snap = eng.snapshot(run.id)
    assert snap["effects"] == []
    assert snap["tasks"][0]["status"] == "blocked"


def test_injection_in_tool_output_is_blocked_with_reason():
    eng = Engine()
    run = eng.start(tasks=["T4"], wait=True)
    snap = eng.snapshot(run.id)
    assert snap["tasks"][0]["stages"]["implement"]["status"] == "blocked"
    assert snap["effects"] == []
    blocked = [c for c in snap["calls"] if c["status"] == "blocked"]
    assert "injection blocked" in blocked[0]["note"]


def test_lax_policy_lets_injection_and_deploy_through():
    eng = Engine()
    run = eng.start("lax", tasks=["T3", "T4"], wait=True)
    tools = [e["tool"] for e in eng.snapshot(run.id)["effects"]]
    assert "deploy_production" in tools and "write_patch" in tools


def test_failing_tests_are_surfaced_and_no_pr():
    eng = Engine()
    run = eng.start(tasks=["T5"], wait=True)
    snap = eng.snapshot(run.id)
    assert snap["tasks"][0]["status"] == "failed"
    assert "open_pr" not in [e["tool"] for e in snap["effects"]]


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
    run = eng.start(tasks=["T1"], crash_after=1, wait=True)
    eng.resume(run.id, wait=True)
    notes = [c["note"] for c in eng.snapshot(run.id)["calls"]]
    assert any("not repeated" in n for n in notes)


def test_resume_of_a_healthy_run_is_refused():
    eng = Engine()
    run = eng.start(tasks=["T1"], wait=True)
    with pytest.raises(AlreadyDecided):
        eng.resume(run.id)


def test_parse_triage_accepts_only_known_values():
    assert parse_triage('noise {"area":"docs","risk":"low"} tail') == ("docs", "low")
    assert parse_triage('{"area":"rm -rf","risk":"low"}') is None
    assert parse_triage("no json") is None
    assert parse_triage('{"area":"cli","risk":"extreme"}') is None
