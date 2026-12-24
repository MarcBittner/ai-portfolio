import pytest

from cases import ECON, ROOMY, hours_pilot, orders_pilot
from margindesk.engine import BadReview, assess, review
from margindesk.words import next_step, reason_text

Z95 = 1.645


def test_order_margin_is_what_is_left_after_product_fees_and_shipping():
    assert ECON.order_margin == pytest.approx(30)


def test_profit_is_the_lift_over_the_comparison_group_less_giveaways_and_costs():
    a = assess(orders_pilot(), ECON, Z95)
    # Lift 0.10 x 2 orders x $30 = $6, less $1 more discount a head, x 20,000 = $100,000 a year.
    # Live 0.9 of the year: 90,000 - 9,000 running - 5,000 one-off.
    assert a.net_mid == pytest.approx(76_000)
    # Standard error 0.01923, so the low lift is 0.06837 and the low yearly effect 62,041.
    assert a.net_low == pytest.approx(41_837, abs=5)
    # (14,000 / 0.9 / 20,000 + 1) / 60
    assert a.break_even_lift == pytest.approx(0.02963, abs=1e-5)


def test_bridge_walks_from_the_claim_to_the_counted_figure_without_a_gap():
    for p in (orders_pilot(), hours_pilot(), orders_pilot(comparison="none", control=None),
              orders_pilot(orders_per_success=None), hours_pilot(budget_cut=0)):
        a = assess(p, ECON, Z95)
        assert p.claim + sum(s.amount for s in a.bridge) == pytest.approx(a.counted, abs=0.01)


def test_bridge_names_each_deduction():
    steps = {s.key: s.amount for s in assess(orders_pilot(), ECON, Z95).bridge}
    assert steps["claim_gap"] == pytest.approx(0)          # 20,000 x 0.3 x 2 x $50 = the claim
    assert steps["anyway"] == pytest.approx(-400_000)      # 20,000 x 0.2 x 2 x $50
    assert steps["not_margin"] == pytest.approx(-80_000)   # 4,000 extra orders x ($50 - $30)
    assert steps["giveaways"] == pytest.approx(-20_000)


def test_a_claim_that_already_left_out_the_comparison_group_is_recounted_in_one_step():
    steps = {s.key: s.amount for s in assess(orders_pilot(claim=210_000), ECON, Z95).bridge}
    assert steps["recount"] == pytest.approx(-10_000)  # 20,000 x 0.10 x 2 x $50 = 200,000
    assert "anyway" not in steps and "claim_gap" not in steps


def test_without_a_fair_comparison_nothing_counts_and_a_test_size_is_given():
    for kind in ("none", "before"):
        a = assess(orders_pilot(comparison=kind), ECON, Z95)
        assert (a.decision, a.reason, a.counted) == ("test", "no_comparison", 0)
        assert a.test.per_arm > 0


def test_no_test_is_worth_running_when_even_the_best_case_loses_money():
    # All 3% credited to the tool: 0.03 x 60 = $1.80 less $2 discount a head.
    a = assess(orders_pilot(comparison="none", control=None, ai=dict(units=1000, successes=30, giveaways=2000)),
               ECON, Z95)
    assert (a.decision, a.reason) == ("stop", "best_case_loses")


def test_a_lift_that_loses_money_is_stopped_even_though_it_is_real():
    a = assess(orders_pilot(ai=dict(units=1000, successes=300, giveaways=9000)), ECON, Z95)
    assert (a.decision, a.reason) == ("stop", "loses_money")  # $6 of margin, $7.90 at the high end, for $8 of discount


def test_a_real_lift_that_might_still_pay_is_not_called_chance():
    p = orders_pilot(ai=dict(units=1000, successes=300, giveaways=8000))
    a = assess(p, ECON, Z95)
    assert (a.decision, a.reason) == ("stop", "no_gain_shown")  # $7 of discount; the high end brings $7.90
    assert "chance" not in reason_text(a.reason, p, a)


def test_a_lift_inside_chance_needs_more_people():
    p = orders_pilot(ai=dict(units=200, successes=60, giveaways=400), control=dict(units=200, successes=40))
    a = assess(p.model_copy(update={"control": p.control.model_copy(update={"giveaways": 200})}), ECON, Z95)
    assert (a.decision, a.reason) == ("test", "too_small")
    # Standard error 0.0428; (2.485 x 0.0428 / (0.10 - 0.0296))^2 x 200 = 456 in each group.
    assert a.test.per_arm == pytest.approx(456, abs=8)
    assert a.test.weeks == 2


def test_a_test_that_would_take_longer_than_half_a_year_is_a_stop():
    p = orders_pilot(annual_units=20_000, run_cost=1000, setup_cost=0,
                     ai=dict(units=1000, successes=204, giveaways=0),
                     control=dict(units=1000, successes=200, giveaways=0))
    a = assess(p, ECON, Z95)
    assert (a.decision, a.reason) == ("stop", "cannot_settle")


def test_a_small_test_with_no_gain_is_not_called_proof_of_a_loss():
    p = orders_pilot(ai=dict(units=90, successes=17), control=dict(units=88, successes=19))
    a = assess(p, ECON, Z95)
    assert a.net_mid < 0 < a.lift_high
    assert (a.decision, a.reason) == ("stop", "no_gain_shown")
    assert "may be chance" in reason_text(a.reason, p, a)


def test_a_test_after_a_before_and_after_claim_is_sized_for_the_gain_that_was_seen():
    p = orders_pilot(comparison="before", annual_units=1_000_000, ai=dict(units=60_000, successes=6900),
                     control=dict(units=60_000, successes=6360), setup_cost=0, build_weeks=0)
    a = assess(p, ECON, Z95)
    assert a.test.gain == pytest.approx(0.009, abs=1e-4)  # 11.5% less 10.6%, not a third of 11.5%
    # Break-even is 10,000 / 1,000,000 / 60 = 0.00017. 2 x 0.115 x 0.885 x (2.487 / 0.00883)^2 = 16,130.
    assert a.test.per_arm == pytest.approx(16_130, rel=0.01)
    assert "0.9 points" in next_step(p, a)


def test_an_unfair_claim_that_no_test_can_settle_in_time_is_a_stop():
    p = orders_pilot(comparison="none", control=None, annual_units=300, orders_per_success=300,
                     ai=dict(units=100, successes=10), run_cost=0, setup_cost=0)
    a = assess(p, ECON, Z95)
    assert (a.decision, a.reason, a.counted) == ("stop", "cannot_settle", 0)
    assert "no fair comparison" in reason_text(a.reason, p, a)


def test_the_same_result_passes_when_the_reader_accepts_the_middle_estimate():
    p = orders_pilot(ai=dict(units=200, successes=60, giveaways=400),
                     control=dict(units=200, successes=40, giveaways=200))
    assert assess(p, ECON, Z95).decision == "test"
    assert assess(p, ECON, 0).decision == "candidate"


def test_hours_become_money_only_up_to_the_budget_that_falls():
    a = assess(hours_pilot(), ECON, Z95)
    assert a.hours_mid == pytest.approx(4000)  # 60,000 x 0.4 x 10 minutes; worth $120,000, but $50,000 falls
    assert a.net_mid == pytest.approx(40_000)
    assert a.net_low == pytest.approx(40_000)
    b = assess(hours_pilot(budget_cut=0), ECON, Z95)
    assert (b.decision, b.reason, b.counted) == ("fix", "no_budget_line", 0)


def test_a_metric_with_no_orders_behind_it_counts_nothing():
    a = assess(orders_pilot(orders_per_success=None), ECON, Z95)
    assert (a.decision, a.reason, a.counted) == ("fix", "no_order_link", 0)


def test_safety_limit_blocks_a_profitable_pilot():
    over = dict(name="Health advice given", checked=400, bad=12, limit_pct=1)
    a = assess(orders_pilot(safety=over), ECON, Z95)
    assert (a.decision, a.reason) == ("fix", "unsafe")


def test_no_bad_answer_in_a_small_sample_does_not_prove_safety():
    # Nought bad in 100 still allows 2.6% (one-sided 95% Wilson: 2.706 / 102.706).
    a = assess(orders_pilot(safety=dict(name="x", checked=100, bad=0, limit_pct=1)), ECON, Z95)
    assert (a.decision, a.reason) == ("fix", "safety_unproven")
    assert a.safety_upper == pytest.approx(0.02635, abs=1e-4)
    assert a.safety_checks_needed == 268
    assert assess(orders_pilot(safety=dict(name="x", checked=268, bad=0, limit_pct=1)), ECON, Z95).decision \
        == "candidate"


# --- the quarter ---------------------------------------------------------------------------------------------

def by_id(r):
    return {p.id: p for p in r.pilots}


def test_the_plan_takes_the_best_set_not_the_best_single():
    big = orders_pilot(id="big", team="A", build_weeks=10, setup_cost=0, annual_units=24_000)
    s1 = orders_pilot(id="s1", team="B", build_weeks=5, setup_cost=0)
    s2 = orders_pilot(id="s2", team="C", build_weeks=5, setup_cost=0)
    r = review(ECON, ROOMY.model_copy(update={"build_weeks": 10}), [big, s1, s2])
    got = by_id(r)
    assert got["big"].counted > got["s1"].counted
    assert [got[i].decision for i in ("big", "s1", "s2")] == ["queue", "scale", "scale"]
    assert got["big"].swap_drops == ["s1", "s2"]
    assert got["big"].swap_cost == pytest.approx(got["s1"].counted + got["s2"].counted - got["big"].counted)


def test_one_team_takes_one_rollout():
    a, b = orders_pilot(id="a"), orders_pilot(id="b", annual_units=30_000)
    r = by_id(review(ECON, ROOMY.model_copy(update={"rollouts_per_team": 1}), [a, b]))
    assert (r["a"].decision, r["b"].decision) == ("queue", "scale")
    assert r["a"].blocked_by == ["team"]


def test_cash_limit():
    r = by_id(review(ECON, ROOMY.model_copy(update={"cash": 4_999}), [orders_pilot()]))
    assert r["a"].decision == "queue" and r["a"].blocked_by == ["cash"]


def test_a_pilot_downstream_loses_the_people_the_upstream_one_keeps():
    up = orders_pilot(id="up", build_weeks=0)
    down = orders_pilot(id="down", team="B", takes_from="up", annual_units=10_000, build_weeks=0)
    got = by_id(review(ECON, ROOMY, [up, down]))
    assert got["down"].removed_units == pytest.approx(2_000)  # 20,000 x 0.10 stay, so they never lapse
    alone = by_id(review(ECON, ROOMY, [down.model_copy(update={"takes_from": None})]))
    assert got["down"].counted < alone["down"].counted


def test_a_downstream_pilot_with_nobody_left_is_not_scaled():
    up = orders_pilot(id="up", build_weeks=0)
    down = orders_pilot(id="down", team="B", takes_from="up", annual_units=6_000, build_weeks=0)
    got = by_id(review(ECON, ROOMY, [up, down]))
    assert got["down"].decision == "queue"
    assert got["down"].blocked_by == ["overlap"]


def test_plan_total_is_the_sum_of_its_rows():
    ps = [orders_pilot(id=str(i), team=str(i), annual_units=10_000 + i * 1000) for i in range(6)]
    r = review(ECON, ROOMY.model_copy(update={"build_weeks": 16}), ps)
    assert r.plan_total == pytest.approx(sum(p.counted for p in r.pilots if p.decision == "scale"))
    assert r.used_weeks <= 16


@pytest.mark.parametrize("pilots, words", [
    ([orders_pilot(), orders_pilot()], "twice"),
    ([orders_pilot(takes_from="zz")], "not in this review"),
    ([orders_pilot(id="a", takes_from="b"), orders_pilot(id="b", takes_from="a")], "circle"),
])
def test_impossible_reviews_are_refused_in_words(pilots, words):
    with pytest.raises(BadReview, match=words):
        review(ECON, ROOMY, pilots)
