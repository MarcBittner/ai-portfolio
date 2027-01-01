from datetime import date

from stalled import compare, funnel
from stalled.data import ORDERS, STEPS, TODAY, Order


def order(stop, value, channel="A", insurer="Medicare", number="R-1"):
    done = 5 if stop is None else stop + 1
    dates = tuple(date(2026, 8, 1) if i < done else None for i in range(len(STEPS)))
    return Order(number, channel, insurer, value, dates, "", "")


def test_money_counts_the_shipments_not_made():
    steps = funnel.steps([order(0, 100), order(1, 100), order(2, 100), order(3, 100), order(None, 100)])
    assert [s["money"] for s in steps] == [200, 200, 200, 100]
    assert [s["people"] for s in steps] == [1, 1, 1, 1]


def test_the_step_losing_most_money_is_not_the_step_losing_most_people():
    steps = funnel.steps(ORDERS)
    assert len(ORDERS) == 600
    assert max(steps, key=lambda s: s["money"])["step"] == 1
    assert max(steps, key=lambda s: s["people"])["step"] == 0


def test_every_order_standing_still_has_waited_two_weeks():
    assert all((TODAY - max(d for d in o.dates if d)).days >= 14 for o in ORDERS if o.stopped_at is not None)


def test_a_channel_that_only_brings_more_hard_cases_is_cleared():
    # Both channels pass 1 of 2 Medicare and 2 of 2 others; A simply brings more Medicare.
    def cell(channel, insurer, passed, lost):
        return [order(None, 1, channel, insurer) for _ in range(passed)] + [order(1, 1, channel, insurer)
                                                                            for _ in range(lost)]

    orders = cell("A", "Medicare", 3, 3) + cell("A", "Other", 2, 0) + cell("B", "Medicare", 1, 1) + cell("B", "Other", 6, 0)
    a, b = compare.channels(orders)
    assert a["raw"] < b["raw"]
    assert a["same_mix"] == b["same_mix"]


def test_in_the_sample_the_tv_gap_disappears_at_the_same_insurer_mix():
    rows = {r["channel"]: r for r in compare.channels(ORDERS)}
    others = [r for c, r in rows.items() if c != "TV ads"]
    assert min(r["raw"] for r in others) - rows["TV ads"]["raw"] > 0.08
    assert abs(rows["TV ads"]["same_mix"] - sum(r["same_mix"] for r in others) / 3) < 0.03
