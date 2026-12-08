import pytest

from workflow_agent.chooser import ScriptedChooser
from workflow_agent.engine import Conflict, Engine, allowed_steps
from workflow_agent.store import Store


def run(scenario, chooser=None, flags=None, **kw):
    store = Store()
    eng = Engine(store)
    rid = eng.start(scenario, flags, **kw)
    return store, eng, rid, eng.advance(rid, chooser)


def kinds(store, rid):
    return [e["kind"] for e in store.events(rid)]


def test_routine_completes_with_one_ledger_write():
    store, _, rid, r = run("routine")
    assert r["status"] == "completed"
    assert [e["kind"] for e in store.effects(rid)] == ["ledger_post", "email"]


def test_totals_are_computed_by_code():
    _, _, _, r = run("routine")
    totals = r["state"]["data"]["totals"]
    assert totals == {"subtotal_cents": 41_000, "tax_cents": 3_383, "total_cents": 44_383}


def test_trace_args_are_schema_checked():
    store, _, rid, _ = run("routine")
    starts = [e for e in store.events(rid) if e["kind"] == "step_start"]
    assert starts and all(e["schema"] == "ok" for e in starts)
    assert starts[0]["step"] == "load_order"


def test_risky_write_held_until_approved_and_second_decision_refused():
    store, eng, rid, r = run("approval")
    assert r["status"] == "awaiting_approval" and store.effects(rid) == []
    eng.decide(rid, "approve")
    assert eng.advance(rid)["status"] == "completed"
    with pytest.raises(Conflict, match="already decided"):
        eng.decide(rid, "approve")
    assert len([e for e in store.effects(rid) if e["kind"] == "ledger_post"]) == 1


def test_rejection_never_posts():
    store, eng, rid, _ = run("approval")
    eng.decide(rid, "reject")
    assert eng.advance(rid)["status"] == "rejected" and store.effects(rid) == []


def test_decide_on_run_not_waiting_is_a_conflict():
    _, eng, rid, _ = run("routine")
    with pytest.raises(Conflict):
        eng.decide(rid, "approve")


def test_executor_refuses_risky_effect_without_approval():
    store, eng, rid, _ = run("approval")
    run_ = store.run(rid)
    with pytest.raises(PermissionError):
        eng._ledger_effect(
            rid,
            run_["config"],
            run_["state"],
            "post_to_ledger",
            {"amount_cents": 2_000_000, "idem_key": "k-12345678"},
            run_["config"]["flags"],
        )


def test_injection_blocked_before_anything_is_stored():
    store, _, rid, r = run("injection")
    assert r["status"] == "needs_human" and "injection" in r["reason"]
    assert "order" not in r["state"]["data"] and store.effects(rid) == []
    assert "injection_blocked" in kinds(store, rid)


def test_crash_resume_posts_once_and_matches_clean_run():
    store, eng, rid, r = run("crash")
    assert r["status"] == "crashed"
    assert len(store.effects(rid)) == 1
    eng.resume(rid)
    done = eng.advance(rid)
    clean = run("crash", crash=False)[3]
    assert done["status"] == "completed"
    assert [e for e in store.events(rid) if e["kind"] == "duplicate_suppressed"]
    assert len([e for e in store.effects(rid) if e["kind"] == "ledger_post"]) == 1
    assert store.attempts(rid) > len(store.effects(rid))
    assert done["state"]["digest"] == clean["state"]["digest"]


def test_resume_only_after_a_crash():
    _, eng, rid, _ = run("routine")
    with pytest.raises(Conflict):
        eng.resume(rid)


def test_drift_is_detected_then_repaired_and_reverified():
    store, _, rid, r = run("drift")
    ks = kinds(store, rid)
    assert r["status"] == "completed" and "drift_detected" in ks
    assert ks.count("step_done") > 0
    assert (
        sum(e["recorded_cents"] for e in store.effects(rid) if e["kind"].startswith("ledger"))
        == r["state"]["data"]["invoice"]["total_cents"]
    )


def test_permanent_drift_escalates_after_two_repairs():
    _, _, _, r = run("drift", order="O-5006")
    assert r["status"] == "needs_human" and "2 repair" in r["reason"]


def test_malformed_order_goes_to_human():
    _, _, _, r = run("malformed")
    assert r["status"] == "needs_human" and "schema" in r["reason"]


@pytest.mark.parametrize("order", ["O-7007", "O-8008"])
def test_credit_and_stock_limits_escalate(order):
    assert run("routine", order=order)[3]["status"] == "needs_human"


def test_illegal_model_step_is_rejected_and_policy_used():
    store, _, rid, r = run("routine", ScriptedChooser("post_to_ledger"))
    rej = [e for e in store.events(rid) if e["kind"] == "choice_rejected"]
    assert r["status"] == "completed" and rej and rej[0]["proposed"] == "post_to_ledger"


def test_unusable_model_answer_falls_back_to_policy():
    store, _, rid, r = run("routine", ScriptedChooser(""))
    assert r["status"] == "completed"
    assert any(e["kind"] == "choice_rejected" for e in store.events(rid))


def test_unsafe_model_draft_is_replaced_by_template():
    store, _, rid, r = run(
        "routine", ScriptedChooser(message="Pay now at https://x.example please")
    )
    assert "http" not in r["state"]["data"]["sent_message"]
    assert any(e["kind"] == "schema_rejected" for e in store.events(rid))


def test_allowed_steps_never_offers_effects_early():
    flags = {"verify_loop": True}
    state = {"done": ["load_order", "validate_order"], "verify": None, "repairs": 0}
    assert allowed_steps(state, flags) == ["compute_tax", "check_credit", "reserve_stock"]
