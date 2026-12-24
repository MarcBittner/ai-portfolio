import pytest

from callrecovery.engine import FAULTS, POLICIES, WRITE_STEPS, StillDown, reconcile, release_check, run_call


def refunds(call):
    return call.system.count("issue_refund")


def said(call, step):
    return [e["claim"] for e in call.events if e.get("step") == step and e.get("claim")]


def test_blind_retry_pays_twice_when_only_the_reply_is_lost():
    call = run_call("retry", "lost_reply", "issue_refund")
    assert refunds(call) == 2
    assert call.verdict()["duplicates"] == ["issue_refund"]


def test_reading_back_alone_still_pays_twice_when_the_write_lands_late():
    assert refunds(run_call("check", "lost_reply", "issue_refund")) == 1
    assert refunds(run_call("check", "late_commit", "issue_refund")) == 2


@pytest.mark.parametrize("fault", FAULTS)
@pytest.mark.parametrize("step", WRITE_STEPS)
def test_keyed_never_writes_twice_or_says_something_untrue(fault, step):
    call = run_call("keyed", fault, step)
    assert call.verdict()["duplicates"] == []
    assert call.verdict()["untrue"] == []
    assert all(call.system.count(s) <= 1 for s in WRITE_STEPS)


def test_when_nothing_can_be_confirmed_the_agent_says_so_and_stops():
    call = run_call("keyed", "outage", "issue_refund")
    assert said(call, "issue_refund") == ["unconfirmed"]
    assert call.pending == "issue_refund"
    assert call.system.count("send_confirmation_text") == 0


def test_old_rules_tell_the_caller_it_failed_when_it_did_not():
    call = run_call("check", "outage", "issue_refund")
    assert call.verdict()["untrue"] == ["issue_refund"]


def test_reconcile_waits_for_the_system_then_finds_the_refund_instead_of_paying_again():
    call = run_call("keyed", "outage", "issue_refund")
    with pytest.raises(StillDown):
        reconcile(call, order_system_up=False)
    assert call.pending == "issue_refund"
    reconcile(call, order_system_up=True)
    assert call.pending is None
    assert [call.system.count(s) for s in WRITE_STEPS] == [1, 1, 1]
    assert call.verdict()["untrue"] == []
    assert any("not sent again" in e["text"] for e in call.events)


def test_reconcile_sends_a_write_that_never_arrived_with_the_same_key():
    call = run_call("keyed", "outage", "issue_refund")
    call.system.records = [r for r in call.system.records if r["step"] != "issue_refund"]
    reconcile(call, order_system_up=True)
    assert refunds(call) == 1


def test_waiting_in_silence_is_measured():
    assert run_call("retry", "outage", "issue_refund").longest_silence() == 6.0
    assert run_call("keyed", "outage", "issue_refund").longest_silence() == 2.0


def test_release_check_blocks_every_rule_except_keyed():
    rows = {r["policy"]: r for r in release_check()}
    assert set(rows) == set(POLICIES)
    assert rows["keyed"]["ship"] and not rows["retry"]["ship"] and not rows["check"]["ship"]
    assert rows["keyed"]["calls"] == len(WRITE_STEPS) * (len(FAULTS) - 1) + 1
    assert rows["retry"]["paid_twice"] > rows["check"]["paid_twice"] > rows["keyed"]["paid_twice"] == 0


def test_a_delayed_copy_is_refused_by_its_key_and_the_log_says_so():
    keyed = run_call("keyed", "late_commit", "issue_refund")
    assert refunds(keyed) == 1
    log = [e["text"] for e in keyed.events if e["kind"] == "system"]
    assert log == ["The delayed issue_refund request arrived. The order system had that key and refused it"]
    unkeyed = run_call("check", "late_commit", "issue_refund")
    assert unkeyed.events[-1]["text"] == "The delayed issue_refund request arrived and was written as well"


def test_work_after_the_call_does_not_run_the_call_clock():
    call = run_call("keyed", "outage", "issue_refund")
    ended = call.clock
    reconcile(call, order_system_up=True)
    assert call.clock == ended
    follow_up = [e for e in call.events if e["text"].startswith("Follow-up")]
    assert len(follow_up) == 2 and all(e["after"] for e in follow_up)


def test_reconcile_claims_nothing_when_the_write_times_out_again():
    call = run_call("keyed", "outage", "issue_refund")
    call.system.fault, call.system.fault_step, call.system.fired = "never_arrived", "send_confirmation_text", False
    with pytest.raises(StillDown):
        reconcile(call, order_system_up=True)
    assert call.pending == "send_confirmation_text"
    assert said(call, "send_confirmation_text") == []


def test_release_check_counts():
    rows = [(r["paid_twice"], r["other_duplicates"], r["untrue"], r["handed_off"], r["longest_silence"])
            for r in release_check()]
    assert rows == [(2, 4, 3, 0, 6.0), (1, 2, 3, 0, 2.0), (0, 0, 0, 3, 2.0)]
