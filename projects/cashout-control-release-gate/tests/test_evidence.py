"""Every expected number here was worked out by hand from the rows in the test."""
import pytest
from helpers import frame, row, rule

from releasegate.evidence import Assumptions, evaluate

A = Assumptions(user_value=20, give_up=0.1, check_pass=0.25, check_cost=1, window_days=30, lockout_cap=1, loss_cap=50,
                min_groups=8)
SHARED = rule(accounts_on_device_ge=3)


def gate(result, key):
    return next(g for g in result["gates"] if g["key"] == key)


def farms(count, size=3, start=0, amount=30.0, **extra):
    """Phones with `size` fraud accounts each. Only accounts from the third on can be seen as shared."""
    return [row(f"F{f}-{i}", 1 + i * 0.1, f"f{f}-{i}", f"FARM{f}", amount=amount, outcome="fraud", **extra)
            for f in range(start, start + count) for i in range(size)]


def crowd(n):
    return [row(f"R{i}", 2, f"r{i}") for i in range(n)]


def test_counts_only_look_back():
    f = frame([row(1, 1, "a", "X"), row(2, 2, "b", "X"), row(3, 3, "a", "X"), row(4, 4, "c", "X")])
    assert f.signal("accounts_on_device")[:4].tolist() == [1, 2, 2, 3]


def test_shared_devices_and_payouts_join_accounts_into_one_group():
    f = frame([row(1, 1, "a", "X"), row(2, 2, "b", "X", payout_id="P"), row(3, 3, "c", "Y", payout_id="P"), row(4, 4, "d")])
    assert f.group[0] == f.group[1] == f.group[2] != f.group[3]


def test_stopped_money_counts_only_fraud_that_nothing_else_stops():
    live = [rule("R1", emulator_is=True)]
    rows = [
        *farms(1),                                                             # third account: $30, new
        *farms(1, start=1, emulator=True, stopped_by="R1"),                    # third account: $30, already stopped
        *[row(f"H{i}", 5 + i, f"h{i}", "HOME") for i in range(4)],              # two real cash-outs of $10
        *[row(f"L{i}", 40 + i, f"l{i}", "LATE", amount=50) for i in range(3)],  # $50 with the window still open
    ]
    r = evaluate(frame(rows), live, [*live, SHARED], A, SHARED)
    assert [(s["key"], s["amount"]) for s in r["bridge"]] == [
        ("claimed", 130), ("open", -50), ("overlap", -30), ("real", -20), ("saved", 30)]
    # Day 1 to day 30 is 30/7 weeks. Fraud loss falls 30, two real users at $20 are lost.
    assert r["change"]["fraud_loss"] == pytest.approx(-30 / (30 / 7))
    assert r["change"]["net_saving"] == pytest.approx((30 - 40) / (30 / 7))
    assert r["verdict"] == "stop"


def test_identity_check_leaks_some_fraud_and_loses_some_real_users():
    rows = [*farms(1), *[row(f"H{i}", 5 + i, f"h{i}", "HOME") for i in range(4)]]
    check = rule(action="verify", accounts_on_device_ge=3)
    r = evaluate(frame(rows), [], [check], A, check)
    weeks = 30 / 7
    assert r["change"]["fraud_loss"] == pytest.approx(-30 * 0.75 / weeks)
    # saves 22.50, costs three checks at $1 and 2 x 10% x $20
    assert r["change"]["net_saving"] == pytest.approx((22.5 - 3 - 4) / weeks)


def test_let_through_sample_speaks_for_everyone_the_rule_stopped():
    live = [rule("R1", emulator_is=True)]
    stopped = [row(i, 3, f"s{i}", emulator=True, stopped_by="R1", outcome="unknown") for i in range(8)]
    watched = [row(8, 3, "s8", emulator=True, stopped_by="R1", outcome="fraud", amount=20),
               row(9, 3, "s9", emulator=True, stopped_by="R1", outcome="real")]
    r = evaluate(frame([*stopped, *watched]), live, [], A, live[0])
    # 10 stopped, 2 watched: each watched one stands for 5; day 3 to day 30 is 4 weeks
    assert r["change"]["fraud_loss"] == pytest.approx(5 * 20 / (28 / 7))
    assert r["live"]["locked_out"] == pytest.approx(1000)
    assert r["proposed"]["locked_out"] == pytest.approx(0)


def test_loosening_without_a_let_through_sample_is_not_enough_evidence():
    live = [rule("R1", emulator_is=True)]
    rows = [*crowd(50), *[row(i, 3, f"s{i}", emulator=True, stopped_by="R1", outcome="unknown") for i in range(20)]]
    r = evaluate(frame(rows), live, [], A, live[0])
    assert r["verdict"] == "wait"
    assert r["evidence"]["blind"] == 20
    assert "nobody knows" in r["reason"]


def test_one_big_ring_is_one_piece_of_evidence():
    ring = [row(f"K{i}", 1 + i * 0.1, f"k{i}", "ONE", outcome="fraud", amount=30) for i in range(40)]
    r = evaluate(frame([*crowd(200), *ring]), [], [SHARED], A, SHARED)
    assert r["change"]["net_saving"] > 0
    assert r["evidence"]["groups"] == pytest.approx(1)
    assert r["verdict"] == "wait"
    many = evaluate(frame([*crowd(200), *farms(13)]), [], [SHARED], A, SHARED)
    assert many["evidence"]["groups"] == pytest.approx(13)
    assert many["verdict"] == "ship"


def test_real_users_locked_out_stops_a_change_that_makes_money():
    homes = [row(f"H{h}-{i}", 5 + i, f"h{h}-{i}", f"HOME{h}") for h in range(2) for i in range(3)]
    f = frame([*crowd(100), *farms(20), *homes])
    r = evaluate(f, [], [SHARED], A, SHARED)
    assert gate(r, "money")["status"] == "pass"
    # 2 of 106 judged real cash-outs
    assert gate(r, "people")["value"] == pytest.approx(2000 / 106)
    assert r["verdict"] == "stop"
    assert evaluate(f, [], [SHARED], A.model_copy(update={"lockout_cap": 60}), SHARED)["verdict"] == "ship"


def test_a_change_that_alters_nothing_does_not_ship():
    r = evaluate(frame(crowd(10)), [], [SHARED], A, SHARED)
    assert r["verdict"] == "stop" and "changes no decision" in r["reason"]


def test_short_window_mistakes_late_fraud_for_real_users():
    late = [row(f"L{f}-{i}", 45, f"l{f}-{i}", f"LATE{f}") for f in range(10) for i in range(3)]
    rows = [*crowd(200), *farms(12), *late]
    assert evaluate(frame(rows), [], [SHARED], A, SHARED)["verdict"] == "ship"
    hasty = A.model_copy(update={"window_days": 5})
    assert evaluate(frame(rows, 5), [], [SHARED], hasty, SHARED)["verdict"] == "stop"


def test_the_families_it_hurts_are_listed_next_to_the_farms_it_catches():
    homes = [row(f"H{i}", 5 + i, f"h{i}", "HOME") for i in range(3)]
    groups = evaluate(frame([*farms(9, size=4), *homes]), [], [SHARED], A, SHARED)["groups"]
    assert [g["outcome"] for g in groups] == ["fraud", "fraud", "fraud", "real"]


def test_a_rule_that_hits_everyone_does_not_need_the_memory_of_all_draws_at_once():
    import tracemalloc
    f, broad = frame(crowd(4000)), rule(amount_ge=0)
    tracemalloc.start()
    evaluate(f, [], [broad], A, broad)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert peak < 15_000_000
