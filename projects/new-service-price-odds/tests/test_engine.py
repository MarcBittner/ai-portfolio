import math
import random

import pytest

from every_way import CHANCE, every_way, one_quarter, queue_order
from price_odds.buyers import BUYERS, PRICES, Buyer
from price_odds.engine import quarter, weighted_pipeline

SUBSETS = {
    "every other, from the first": BUYERS[0::2],
    "every other, from the second": BUYERS[1::2],
    "four from each group": BUYERS[0:4] + BUYERS[8:12] + BUYERS[16:20],
}


def close(a, b):
    assert math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9), (a, b)


@pytest.mark.parametrize("price", PRICES)
@pytest.mark.parametrize("name", SUBSETS)
def test_same_as_trying_every_way(name, price):
    slow = every_way(SUBSETS[name], price, target=90_000)
    fast = quarter(SUBSETS[name], price, target=90_000)
    assert slow["ways"] == 4096
    for key in ("chance", "delivered", "waiting", "left"):
        close(fast[key], slow[key])


@pytest.mark.parametrize("price", PRICES)
def test_random_quarters_for_all_24(price):
    rng, n = random.Random(20260101), 200_000
    ordered = queue_order(BUYERS)
    odds = [CHANCE[b.stage] if price <= b.highest else 0.0 for b in ordered]
    hits = sum(
        one_quarter(ordered, price, [rng.random() < q for q in odds])[0] >= 150_000
        for _ in range(n)
    )
    p = quarter(BUYERS, price)["chance"]
    assert abs(hits / n - p) <= 4 * math.sqrt(p * (1 - p) / n)


@pytest.mark.parametrize("price", PRICES)
def test_probabilities_add_to_one(price):
    close(quarter(BUYERS, price)["total"], 1.0)


@pytest.mark.parametrize("price", PRICES)
def test_sold_equals_the_weighted_pipeline_to_the_cent(price):
    out = quarter(BUYERS, price)
    assert round(out["delivered"] + out["waiting"], 2) == round(weighted_pipeline(BUYERS, price), 2)


@pytest.mark.parametrize("price", PRICES)
def test_two_experts_never_lower_the_chance_and_no_hours_deliver_nothing(price):
    one = quarter(BUYERS, price)
    assert quarter(BUYERS, price, hours_per_week=64)["chance"] >= one["chance"] - 1e-12
    none = quarter(BUYERS, price, hours_per_week=0)
    assert none["delivered"] == 0 and none["chance"] == 0


def test_a_study_ending_at_hour_416_counts_and_one_hour_later_does_not():
    # Decided in week 11, so the expert starts at hour 352; a standard study's field time ends at 416.
    sure = (Buyer("A", "banks and insurers", "standard", 30_000, "proposal sent", 11),)
    assert quarter(sure, 30_000)["delivered"] == 15_000
    first = Buyer("B", "banks and insurers", "quick", 30_000, "proposal sent", 10)
    # Quick from hour 320 to 346, then the next starts at 352 either way.
    assert quarter((first,) + sure, 30_000)["delivered"] == 24_000
    assert quarter(sure, 30_000, end_hour=416)["delivered"] == 15_000
    assert quarter(sure, 30_000, end_hour=415)["delivered"] == 0


def test_a_price_equal_to_the_highest_yes_counts_as_in():
    one = (Buyer("A", "software firms", "standard", 30_000, "proposal sent", 1),)
    assert quarter(one, 30_000)["buyers_in"] == 1
    assert quarter(one, 36_000)["buyers_in"] == 0


def test_chances_a_third_lower():
    one = (Buyer("A", "software firms", "standard", 30_000, "proposal sent", 1),)
    close(quarter(one, 30_000, target=30_000, scale=2 / 3)["chance"], 1 / 3)


def test_no_buyer_decides_so_late_that_only_the_calendar_keeps_the_study_waiting():
    # So every waiting study waits because the expert was busy, which is what the page says.
    for b in BUYERS:
        assert quarter((b,), 18_000)["studies_waiting"] == 0, b.name
