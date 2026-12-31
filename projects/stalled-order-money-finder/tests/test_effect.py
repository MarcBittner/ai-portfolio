import pytest

from stalled import effect, replies
from stalled.data import ORDERS
from stalled.reader import DOCTOR_REASONS, recorded

READ = {o.number: recorded()[o.note] for o in ORDERS if o.note}
SAVEABLE = [o for o in ORDERS if o.stopped_at == 1 and READ[o.number] in DOCTOR_REASONS]


def test_interval_matches_newcombes_method():
    # Reference values from statsmodels confint_proportions_2indep(method="newcomb").
    assert effect.interval(56, 70, 48, 80) == pytest.approx((0.2, 0.05243, 0.33387), abs=1e-4)
    assert effect.interval(2, 3, 1, 3)[1:] == pytest.approx((-0.31580, 0.71778), abs=1e-4)


def test_a_range_over_zero_cannot_be_told():
    assert effect.verdict(-0.1, 0.4) == "cannot tell"
    assert effect.verdict(0.1, 0.4) == "helps"
    assert effect.verdict(-0.4, -0.1) == "hurts"


def test_half_go_in_week_one_and_half_in_week_three_by_lot():
    a = replies.run(SAVEABLE, {o.number for o in SAVEABLE}, READ, seed=1)
    b = replies.run(SAVEABLE, {o.number for o in SAVEABLE}, READ, seed=2)
    assert abs(len(a["first"]) - len(a["later"])) <= 1
    assert not set(a["first"]) & set(a["later"])
    assert set(a["first"]) | set(a["later"]) == {o.number for o in SAVEABLE}
    assert a["first"] != b["first"]
    assert [w["sent"] for w in a["weeks"]] == [len(a["first"]), 0, len(a["later"]), 0]
    assert a == replies.run(SAVEABLE, {o.number for o in SAVEABLE}, READ, seed=1)


def test_struck_orders_are_sent_nothing():
    keep = {o.number for o in SAVEABLE[:10]}
    out = replies.run(SAVEABLE, keep, READ, seed=3)
    assert set(out["first"]) | set(out["later"]) == keep


def test_asking_for_everything_shows_an_effect_and_two_requests_cannot():
    full = replies.run(SAVEABLE, {o.number for o in SAVEABLE}, READ, seed=5)
    assert full["effect"]["verdict"] == "helps"
    assert full["weeks"][-1]["money_back"] > 0
    two = replies.run(SAVEABLE, {SAVEABLE[0].number, SAVEABLE[1].number}, READ, seed=5)
    assert two["effect"]["verdict"] == "cannot tell"


def test_one_approved_request_has_no_comparison_group():
    one = replies.run(SAVEABLE, {SAVEABLE[0].number}, READ, seed=5)
    assert one["effect"]["verdict"] == "cannot tell" and one["effect"]["low"] is None


def test_a_request_for_the_wrong_item_brings_fewer_replies():
    wrong = {n: ("quantity" if r == "signature" else "signature") for n, r in READ.items()}
    everyone = {o.number for o in SAVEABLE}
    got = {name: sum(replies.run(SAVEABLE, everyone, read, seed=s)["came_back"] for s in range(20))
           for name, read in (("right", READ), ("wrong", wrong))}
    assert got["wrong"] < got["right"] * 0.6
