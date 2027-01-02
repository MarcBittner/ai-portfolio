"""No look into the future, the same files twice, limits that hold, and the price levels against the truth."""

import datetime as dt
import hashlib
from pathlib import Path

import numpy as np
import pytest

from market.make_market import Market, to_db, true_levels
from training import data as sales
from training import model as models
from training.levels import price_levels

ROOT = Path(__file__).parent.parent
UNTIL = sales.CUT + dt.timedelta(28)
SMALL = {"num_leaves": 15, "min_data_in_leaf": 20, "rounds": 80, "half_life": 6}


@pytest.fixture(scope="module")
def small():
    return to_db(Market(11).sales(12, train_n=6000, test_n=600))


def test_every_input_is_known_when_the_car_is_listed(small):
    data = sales.read(small, sales.CUT, UNTIL)
    assert sales.late_inputs([n for n in data if n not in [*sales.LABELS, "month", "days_old"]]) == []


def test_an_input_known_only_after_the_sale_started_is_refused(small):
    leaking = sales.SQL.replace("kind, model_line,", "kind, highest_bid, model_line,")
    assert sales.late_inputs(["miles", "bids", "highest_bid"]) == ["bids", "highest_bid"]
    with pytest.raises(ValueError, match="highest_bid"):
        sales.read(small, sales.CUT, UNTIL, sql=leaking)


def test_a_car_sold_twice_stays_on_one_side_of_the_cut(small):
    train = models.training_set(small, "c1", sales.CUT)
    test = sales.read(small, sales.CUT, UNTIL)
    assert not set(train["car_key"]) & set(test["car_key"])
    assert max(train["sold_on"]) < str(sales.CUT)


def test_training_code_never_reads_the_market():
    for path in (ROOT / "training").glob("*.*"):
        assert "market" not in path.read_text(), path.name


@pytest.mark.parametrize("version", ["present", "c1", "c3"])
def test_the_same_files_come_out_twice_and_later_sales_change_nothing(small, version):
    def checksum(con):
        model = models.fit(models.training_set(con, version, sales.CUT), version, SMALL)
        return hashlib.sha256(model.booster.model_to_string().encode()).hexdigest()

    first = checksum(small)
    changed = to_db(Market(11).sales(12, train_n=6000, test_n=600))
    changed.execute("UPDATE sales SET price = price * 3 WHERE sold_on >= ?", (str(sales.CUT),))
    assert checksum(changed) == first


def test_more_miles_never_raise_and_a_better_grade_never_lowers_the_price(small):
    model = models.fit(models.training_set(small, "c1", sales.CUT), "c1", SMALL)
    cars = sales.read(small, sales.CUT, UNTIL)
    for name, values, sign in [("miles", np.linspace(0, 250_000, 40), -1), ("grade", np.linspace(0, 5, 51), 1)]:
        prices = np.array([model.predict(dict(cars, **{name: np.full(len(cars["price"]), v)})) for v in values])
        assert (sign * np.diff(prices, axis=0)).min() >= -1e-6, name


def test_the_price_levels_found_are_close_to_the_ones_the_data_was_made_from(capsys):
    con = to_db(Market(2027).sales(2028))
    found = price_levels(models.training_set(con, "c3", sales.CUT))
    truth = true_levels(np.random.default_rng(2027))  # the market draws its levels first from its seed
    kinds = ["small car", "family car", "small SUV", "large SUV", "pickup", "diesel pickup", "van", "electric car"]
    gaps = {k: max(abs(found[k][m] - (truth[i, m] - truth[i, 23])) for m in range(24)) for i, k in enumerate(kinds)}
    worst = max(gaps, key=gaps.get)
    with capsys.disabled():
        print(f"\nlargest gap between a level found and the true one: {100 * gaps[worst]:.1f}% ({worst})")
    assert gaps[worst] < 0.05
