"""Round numbers, so every expected value in the tests can be worked out on paper."""
from margindesk.models import Economics, Limits, Pilot

# 50 x (1 - 0.30 - 0.02) - 4 = 30 a order
ECON = Economics(order_value=50, product_cost_pct=30, payment_fee_pct=2, shipping_cost=4)
ROOMY = Limits(build_weeks=100, cash=1_000_000, rollouts_per_team=9, sureness="95")


def orders_pilot(**over) -> Pilot:
    base = dict(
        id="a", name="Pilot A", team="Retention", claim=600_000, comparison="random",
        ai=dict(units=1000, successes=300, giveaways=2000),
        control=dict(units=1000, successes=200, giveaways=1000),
        annual_units=20_000, value_kind="orders", orders_per_success=2,
        run_cost=10_000, setup_cost=5_000, build_weeks=5.2,
    )
    return Pilot(**{**base, **over})


def hours_pilot(**over) -> Pilot:
    base = dict(
        id="h", name="Hours pilot", team="Customer care", claim=300_000, comparison="random",
        ai=dict(units=2000, successes=1000), control=dict(units=2000, successes=200),
        annual_units=60_000, value_kind="hours", minutes_per_success=10, hourly_cost=30,
        budget_cut=50_000, run_cost=10_000, setup_cost=0, build_weeks=0,
    )
    return Pilot(**{**base, **over})
