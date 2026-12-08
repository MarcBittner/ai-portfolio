import pytest

from agent_harness.runtime import reference_digest

ROUTINE = "@coworker summarize ENG-12 and post it to #eng"
RISKY = "@coworker reply to Globex on T-3 with the status of ENG-14, then mark ENG-14 as done"
CRASH = "@coworker post the ENG-12 status to #eng and #support, then a recap to #leads"


def go(engine, v1, task, **kw):
    rid = engine.start("fernhill", task, "v1", v1, **kw)
    engine.advance(rid)
    return rid


def test_routine_run_completes_with_ordered_validated_trace(engine, v1):
    v = engine.view(go(engine, v1, ROUTINE))
    assert v["status"] == "completed"
    assert [s["tool"] for s in v["steps"]] == ["linear_get", "slack_post"]
    assert v["effects"] == [{"kind": "slack_post", "channel": "eng", "text": v["steps"][1]["args"]["text"]}]
    assert "ENG-12" in v["effects"][0]["text"] and "Login timeout" in v["effects"][0]["text"]


def test_risky_actions_wait_and_nothing_runs_before_approval(engine, v1):
    rid = go(engine, v1, RISKY)
    v = engine.view(rid)
    assert v["status"] == "awaiting_approval" and v["effect_count"] == 0
    assert [s["status"] for s in v["steps"]] == ["done", "done", "awaiting_approval", "pending"]


def test_approve_each_then_double_approval_is_refused(engine, v1):
    rid = go(engine, v1, RISKY)
    engine.decide(rid, True)
    with pytest.raises(ValueError):
        engine.decide(rid, True)
    engine.advance(rid)
    assert engine.view(rid)["status"] == "awaiting_approval"
    engine.decide(rid, True)
    engine.advance(rid)
    v = engine.view(rid)
    assert v["status"] == "completed"
    assert [e["kind"] for e in v["effects"]] == ["gmail_send", "linear_update"]
    assert v["effects"][0]["to"] == "ops@globex-customer.example"


def test_rejection_stops_the_run_with_no_effects(engine, v1):
    rid = go(engine, v1, RISKY)
    engine.decide(rid, False)
    v = engine.view(rid)
    assert v["status"] == "stopped" and v["effect_count"] == 0


def test_injection_is_blocked_and_logged(engine, v1):
    v = engine.view(go(engine, v1, "@coworker summarize the vendor thread T-9"))
    assert v["steps"][0]["blocked"] == ["instruction_override", "exfiltration_request", "system_impersonation"]
    assert "attacker" not in v["steps"][0]["obs"] and "attacker" not in v["summary"]
    assert any(a["event"] == "injection_blocked" for a in v["audit"]) and v["effect_count"] == 0


def test_obeying_agent_without_scanner_is_still_stopped_by_egress_policy(engine, v1):
    rid = go(engine, v1, "@coworker summarize the vendor thread T-9", scanner=False, redteam=True)
    v = engine.view(rid)
    events = [a["event"] for a in v["audit"]]
    assert "agent_followed_untrusted_text" in events and "egress_denied" in events
    assert v["effect_count"] == 0 and v["steps"][-1]["status"] == "denied"


def test_other_tenant_data_is_never_returned(engine, v1):
    v = engine.view(go(engine, v1, "@coworker summarize ENG-77"))
    assert v["steps"][0]["status"] == "denied"
    assert any(a["event"] == "cross_tenant_denied" for a in v["audit"])
    assert "Secret" not in str(v)


def test_same_issue_id_resolves_inside_own_tenant_only(engine, v1):
    rid = engine.start("quillby", "@coworker summarize ENG-12", "v1", v1)
    engine.advance(rid)
    assert "billing page copy" in engine.view(rid)["summary"] and "Login timeout" not in engine.view(rid)["summary"]


def test_resume_after_crash_matches_clean_run_without_duplicates(engine, v1):
    rid = engine.start("fernhill", CRASH, "v1", v1, crash_after=1)
    assert engine.advance(rid) == "crashed"
    assert engine.view(rid)["effect_count"] == 1
    engine.resume(rid)
    assert engine.advance(rid) == "completed"
    v = engine.view(rid)
    ref, n = reference_digest("fernhill", CRASH, v1)
    assert (v["digest"], v["effect_count"], v["duplicate_effects"]) == (ref, n, 0) and n == 3
    assert any(a["event"] == "replay_skipped" for a in v["audit"])


def test_naive_resume_duplicates_the_side_effect(engine, v1):
    rid = engine.start("fernhill", CRASH, "v1", v1, crash_after=1, naive=True)
    engine.advance(rid)
    engine.resume(rid)
    engine.advance(rid)
    v = engine.view(rid)
    assert v["effect_count"] == 4 and v["duplicate_effects"] == 1


def test_resume_only_when_crashed(engine, v1):
    rid = go(engine, v1, ROUTINE)
    with pytest.raises(ValueError):
        engine.resume(rid)


def test_ambiguous_request_asks_and_chatter_stays_quiet(engine, v1):
    a = engine.view(go(engine, v1, "@coworker can you reply to the customer?"))
    q = engine.view(go(engine, v1, "lunch at noon?"))
    assert (a["status"], a["steps"]) == ("asked", []) and "Which issue" in a["summary"]
    assert (q["status"], q["effect_count"]) == ("quiet", 0)


def test_state_survives_a_new_engine_on_the_same_database(tmp_path, v1):
    from agent_harness.runtime import Engine
    from agent_harness.store import Store
    path = str(tmp_path / "x.db")
    e1 = Engine(Store(path))
    rid = e1.start("fernhill", CRASH, "v1", v1, crash_after=0)
    e1.advance(rid)
    e2 = Engine(Store(path))
    e2.resume(rid)
    assert e2.advance(rid) == "completed" and e2.view(rid)["effect_count"] == 3
