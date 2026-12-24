"""Sample run, by hand. 9 closed days at 50 percent of dues / 30:
186 -> 27.90, 120 -> 18.00, 60 -> 9.00, 600 -> 90.00 capped at 75.00."""
import pytest

from resumegate import engine, seed
from resumegate.store import Store


@pytest.fixture
def s(tmp_path):
    store = Store(tmp_path / "w")
    seed.fill(store)
    yield store
    store.close()


def by_member(s, run=1):
    out = {}
    for a in engine.view(s, run)["actions"]:
        out.setdefault(a["member"], {})[a["kind"]] = a
    return out


def paid(s, run=1):
    return sorted((c["member"], c["amount_cents"]) for c in s.landed() if c["kind"] == "credit" and c["run"] == run)


def test_amounts_are_the_ones_worked_out_by_hand():
    assert engine.amount(18600, 9, {"percent": 50, "cap_cents": 7500}) == 2790
    assert engine.amount(12000, 9, {"percent": 50, "cap_cents": 7500}) == 1800
    assert engine.amount(60000, 9, {"percent": 50, "cap_cents": 7500}) == 7500
    assert engine.amount(60000, 9, {"percent": 50, "cap_cents": None}) == 9000
    assert engine.amount(1000, 5, {"percent": 25, "cap_cents": None}) == 42  # 41.67 rounds up


def test_first_screen_verdicts(s):
    m = by_member(s)
    assert {k: v["credit"]["verdict"] for k, v in m.items()} == {
        "LC-1042": "done", "LC-1057": "resend_same_key", "LC-1063": "done", "LC-1071": "withdraw",
        "LC-1088": "send", "LC-1103": "ask_person", "LC-1116": "reapprove"}
    assert m["LC-1042"]["message"]["verdict"] == "look_up"
    assert m["LC-1063"]["message"]["verdict"] == "send"
    assert m["LC-1057"]["message"]["verdict"] == "blocked"
    assert engine.view(s, 1)["left_out"] == [{"member": "LC-1094", "reason": "membership is paused"}]


def test_plain_retry_overpays_by_the_hand_sum_and_touches_nothing(s):
    before = s.landed()
    n = engine.plain_retry(s, 1)
    # 18.00 twice, 27.90 twice, 9.00 the desk already gave, 27.90 instead of 18.00
    assert {w["member"]: w["over_cents"] for w in n["wrong"]} == {
        "LC-1057": 1800, "LC-1103": 2790, "LC-1071": 900, "LC-1116": 990}
    assert n["over_cents"] == 6480
    assert s.landed() == before


def finish(s):
    m = by_member(s)
    engine.answer(s, 1, m["LC-1103"]["credit"]["id"], landed=True)
    c = m["LC-1116"]["credit"]
    engine.approve(s, 1, [(c["id"], c["digest"])])
    engine.work(s, 1)


def test_resume_then_two_decisions_pays_everyone_exactly_once(s):
    engine.work(s, 1)
    v = engine.view(s, 1)
    assert sorted((a["member"], a["verdict"]) for a in v["actions"] if a["needs_person"]) == [
        ("LC-1103", "ask_person"), ("LC-1116", "reapprove")]
    assert v["status"] == "needs a person"
    finish(s)
    v = engine.view(s, 1)
    assert v["status"] == "finished" and v["audit"]["wrong"] == []
    assert paid(s) == [("LC-1042", 2790), ("LC-1057", 1800), ("LC-1063", 2790), ("LC-1088", 7500),
                       ("LC-1103", 2790), ("LC-1116", 1800)]
    texts = [c for c in s.landed() if c["kind"] == "message"]
    assert len(texts) == 6 and len({c["member"] for c in texts}) == 6
    assert next(c for c in texts if c["member"] == "LC-1116")["amount_cents"] == 1800


def test_a_second_resume_of_a_finished_run_sends_nothing(s):
    engine.work(s, 1)
    finish(s)
    n = len(s.landed())
    engine.work(s, 1)
    assert len(s.landed()) == n


def test_six_hours_later_the_key_is_forgotten_and_the_advice_changes(s):
    s.advance(6 * 60)
    a = by_member(s)["LC-1057"]["credit"]
    assert a["verdict"] == "ask_person" and "24" in a["reason"]


def test_wrong_human_answer_shows_in_the_audit(s):
    a = by_member(s)["LC-1103"]["credit"]
    engine.answer(s, 1, a["id"], landed=False)
    engine.work(s, 1)
    wrong = engine.view(s, 1)["audit"]["wrong"]
    assert [(w["member"], w["over_cents"]) for w in wrong] == [("LC-1103", 2790)]


def test_approval_is_refused_when_the_call_changed_while_reading(s):
    a = by_member(s)["LC-1116"]["credit"]
    s.save_member("lakeside", "LC-1116", dues_cents=6000)
    with pytest.raises(engine.Conflict, match="changed"):
        engine.approve(s, 1, [(a["id"], a["digest"])])


def test_outcome_question_is_only_open_when_the_outcome_is_unknown(s):
    with pytest.raises(engine.Conflict):
        engine.answer(s, 1, by_member(s)["LC-1088"]["credit"]["id"], landed=True)


def test_uncertain_and_changed_then_found_missing_needs_approval_at_the_new_amount(s):
    s.save_member("lakeside", "LC-1057", dues_cents=6000)
    a = by_member(s)["LC-1057"]["credit"]
    assert a["verdict"] == "ask_person"
    engine.answer(s, 1, a["id"], landed=False)
    a = by_member(s)["LC-1057"]["credit"]
    assert a["verdict"] == "reapprove" and a["current_call"]["amount_cents"] == 900


def test_harmless_change_keeps_the_approval(s):
    a = by_member(s)["LC-1088"]["credit"]
    assert a["verdict"] == "send" and a["changes"] == ["dues: $600.00 to $540.00"]


def test_reject_takes_the_message_with_it(s):
    a = by_member(s)["LC-1116"]["credit"]
    engine.reject(s, 1, a["id"])
    engine.work(s, 1)
    m = by_member(s)["LC-1116"]
    assert m["credit"]["verdict"] == m["message"]["verdict"] == "closed"


@pytest.mark.parametrize("batch", [1, 2, 3, 4])
@pytest.mark.parametrize("landed", [0, 1, 2, 3])
def test_killed_anywhere_nobody_is_paid_twice(s, batch, landed):
    """A new run for the other closure, killed at every point, then resumed with truthful answers."""
    ids = ["LC-1042", "LC-1057", "LC-1063", "LC-1088", "LC-1103"]
    run = engine.plan(s, "lakeside", "Courts", "2026-05-01", "2026-05-06", ids)
    engine.approve(s, run, [(a["id"], a["digest"]) for a in engine.view(s, run)["actions"] if a["kind"] == "credit"])

    def die():
        raise engine.Killed
    try:
        engine.work(s, run, kill=(batch, landed), on_kill=die)
    except engine.Killed:
        pass
    s.advance(10)
    engine.work(s, run)
    for a in engine.view(s, run)["actions"]:
        if a["verdict"] == "ask_person":
            truth = any(c["member"] == a["member"] and c["run"] == run and c["kind"] == "credit" for c in s.landed())
            engine.answer(s, run, a["id"], landed=truth)
    engine.work(s, run)
    assert engine.view(s, run)["status"] == "finished"
    # 6 closed days: 186 -> 18.60, 120 -> 12.00, 540 -> 54.00
    assert paid(s, run) == [("LC-1042", 1860), ("LC-1057", 1200), ("LC-1063", 1860), ("LC-1088", 5400),
                            ("LC-1103", 1860)]
    assert len([c for c in s.landed() if c["run"] == run and c["kind"] == "message"]) == 5


def test_another_tenants_member_reads_exactly_like_an_unknown_one(s):
    run = engine.plan(s, "lakeside", "Courts", "2026-05-01", "2026-05-06", ["LC-1042", "HS-2207", "LC-9999"])
    out = engine.view(s, run)["left_out"]
    assert [o["member"] for o in out] == ["HS-2207", "LC-9999"] and out[0]["reason"] == out[1]["reason"]
    with pytest.raises(engine.Conflict):
        s.save_member("lakeside", "HS-2207", dues_cents=1)


def test_a_second_run_for_the_same_closure_leaves_out_who_is_already_covered(s):
    with pytest.raises(engine.Refused, match="run 1"):
        engine.plan(s, "lakeside", "Pool", "2026-05-06", "2026-05-13", ["LC-1042"])


def test_short_closure_and_bad_dates_are_refused(s):
    with pytest.raises(engine.Refused, match="5 days"):
        engine.plan(s, "lakeside", "Courts", "2026-05-01", "2026-05-04", ["LC-1042"])
    with pytest.raises(engine.Refused, match="before"):
        engine.plan(s, "lakeside", "Courts", "2026-05-04", "2026-05-01", ["LC-1042"])


def test_same_key_with_another_amount_is_refused_by_the_billing_system(s):
    c = next(c for c in s.landed() if c["kind"] == "credit" and c["key"])
    with pytest.raises(ValueError, match="different"):
        s.call({"tool": "billing.credit", "tenant": "lakeside", "member": c["member"], "amount_cents": 1}, 1,
               c["key"])
