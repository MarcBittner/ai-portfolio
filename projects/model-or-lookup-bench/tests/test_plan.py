"""Prices worked out by hand first. 30 an hour is 0.50 a minute, so two minutes by hand cost 1.00 an order."""
import pytest

from stepbench.plan import (
    Counts,
    Money,
    Route,
    StepMoney,
    clean_orders_needed,
    options,
    upper_bound,
    volume_where_it_pays,
)

MONEY = Money(volume=10_000, hourly=30, slip=0.10, model_price=0.01)


def step(**over):
    return StepMoney(**({"minutes": 2, "confirm": 24, "mistake": 10, "rule_keep": 0, "model_keep": 0} | over))


def best(counts, s, money=MONEY):
    return options(counts, s, money)[0]


def test_upper_bound_against_closed_forms():
    assert upper_bound(0, 59) == pytest.approx(1 - 0.05 ** (1 / 59), abs=1e-6)  # 4.95%: the "rule of three"
    assert upper_bound(0, 20) == pytest.approx(0.1391, abs=1e-4)
    assert upper_bound(1, 20) == pytest.approx(0.2161, abs=1e-4)  # printed Clopper-Pearson tables
    assert upper_bound(20, 20) == 1
    assert upper_bound(0, 0) == 1


def test_no_mistake_in_eighty_is_not_proof_when_a_mistake_is_dear():
    # Alone: 0.8 x 3.675% x 10 + 0.2 x 1.00 = 0.494. Confirmed: 0.8 x (0.20 + 3.675% x 10% x 10) + 0.2 = 0.389.
    b = best(Counts(100, Route(80, 0), Route(0, 0), Route(0, 0)), step())
    assert (b["shape"], b["rule_mode"]) == ("rule", "confirm")
    assert b["per_order"] == pytest.approx(0.3894, abs=1e-3)


def test_same_evidence_runs_alone_when_a_mistake_is_cheap():
    # Alone: 0.8 x 3.675% x 2 + 0.2 = 0.2588. Confirmed: 0.8 x (0.20 + 0.00735) + 0.2 = 0.3659.
    b = best(Counts(100, Route(80, 0), Route(0, 0), Route(0, 0)), step(mistake=2))
    assert (b["shape"], b["rule_mode"]) == ("rule", "alone")
    assert b["per_order"] == pytest.approx(0.2588, abs=1e-3)


def test_too_few_orders_a_month_means_do_not_build():
    # 80 a month to keep it working over 100 orders is 0.80 each: 1.06 against 1.00 by hand.
    low = Money(volume=100, hourly=30, slip=0.10, model_price=0.01)
    b = best(Counts(100, Route(80, 0), Route(0, 0), Route(0, 0)), step(mistake=2, rule_keep=80), low)
    assert b["shape"] == "hand"


def test_model_takes_only_what_the_rule_leaves():
    counts = Counts(1000, Route(700, 0), Route(300, 0), Route(1000, 3))
    b = best(counts, step(mistake=5))
    assert b["shape"] == "rule+model"
    assert b["hand_share"] == 0


def test_model_that_adds_nothing_loses_to_the_plain_rule():
    # The rule answers everything. Even free upkeep does not help: a tie goes to the simpler way.
    free = Money(volume=10_000, hourly=30, slip=0.10, model_price=0)
    assert best(Counts(500, Route(500, 0), Route(0, 0), Route(500, 0)), step(), free)["shape"] == "rule"


def test_bad_rule_is_replaced_by_hand_work():
    # Half of its answers are wrong: even a confirming clerk lets too much through at 100 a mistake.
    b = best(Counts(100, Route(100, 50), Route(0, 0), Route(0, 0)), step(mistake=100))
    assert b["shape"] == "hand"


def test_clean_orders_needed_is_the_first_count_where_alone_is_cheaper():
    s = step()
    n = clean_orders_needed(Route(80, 0), s, MONEY)
    assert upper_bound(0, 80 + n) * 10 <= 0.20 + upper_bound(0, 80 + n) * 1
    assert upper_bound(0, 80 + n - 1) * 10 > 0.20 + upper_bound(0, 80 + n - 1) * 1
    # by hand: ub x 9 <= 0.20, so ub <= 2.22%, so n >= ln 0.05 / ln 0.97778 = 133.3
    assert 80 + n == 134


def test_volume_where_the_model_pays():
    # It saves 0.10 an order and costs 200 a month to keep: 2,000 orders.
    assert volume_where_it_pays(0.50, 0.40, 200) == 2000
    assert volume_where_it_pays(0.40, 0.50, 200) is None


def test_counts_that_cannot_be_are_refused():
    with pytest.raises(ValueError):
        Route(5, 6)
    with pytest.raises(ValueError):
        Counts(10, Route(8, 0), Route(3, 0), Route(0, 0))
