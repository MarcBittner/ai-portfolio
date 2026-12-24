"""Five orders, worked out by hand.

Address A: order 1 on Mar 2 is fraud, disputed Mar 20, the chargeback row loads Mar 27.
           order 2 on Mar 10 is good.   Nothing had loaded yet: production sees 0.
           order 3 on Mar 23 is good.   Disputed three days ago, not loaded: production sees 0.
           order 4 on Mar 30 is good.   Loaded three days ago: production sees 1.
Address B: order 5 on Mar 30 is good and has no history.
"""

from datetime import datetime

import numpy as np
import pytest

from replaygate.replay import FeatureError, Warehouse

LEAKY = """SELECT o.order_id, count(c.order_id) AS value
FROM orders o LEFT JOIN chargebacks c ON c.ship_address_id = o.ship_address_id GROUP BY o.order_id"""
BY_DISPUTE = LEAKY.replace(" GROUP BY", " AND c.disputed_at < o.cutoff_at GROUP BY")
BY_LOAD = LEAKY.replace(" GROUP BY", " AND c.loaded_at < o.cutoff_at GROUP BY")


def ts(day, hour=0, month=3):
    return datetime(2025, month, day, hour)


def order(i, at, address, device=None, buyer=None, amount=100.0):
    return dict(order_id=i, ordered_at=at, buyer_id=buyer or i, device_id=device or i, ship_address_id=address,
                amount=amount, account_age_days=10, ip_ship_km=5.0, express=0, avs_match=1)


@pytest.fixture
def wh():
    orders = [order(1, ts(2, 9), 7), order(2, ts(10, 9), 7), order(3, ts(23, 9), 7),
              order(4, ts(30, 9), 7), order(5, ts(30, 12), 8)]
    charge = [dict(order_id=1, buyer_id=1, device_id=1, ship_address_id=7, amount=100.0,
                   disputed_at=ts(20), loaded_at=ts(27, 3))]
    return Warehouse.from_rows(orders, charge)


def both(wh, sql):
    return list(wh.backfill(sql)), list(wh.replay(sql))


def test_count_without_a_date_sees_the_orders_own_future(wh):
    assert both(wh, LEAKY) == ([1, 1, 1, 1, 0], [0, 0, 0, 1, 0])


def test_dispute_date_still_leaks_between_dispute_and_load(wh):
    assert both(wh, BY_DISPUTE) == ([0, 0, 1, 1, 0], [0, 0, 0, 1, 0])


def test_load_date_is_the_same_both_ways(wh):
    assert both(wh, BY_LOAD) == ([0, 0, 0, 1, 0], [0, 0, 0, 1, 0])


def test_same_day_orders_cannot_see_each_other():
    """Two orders, one device, one day. The backfill counts 2 for both; at checkout each stands alone."""
    w = Warehouse.from_rows([order(1, ts(2, 9), 7, device=3), order(2, ts(2, 17), 8, device=3)], [])
    sql = "SELECT order_id, count(*) OVER (PARTITION BY device_id) AS value FROM orders"
    assert both(w, sql) == ([2, 2], [1, 1])


def test_todays_order_is_not_in_history_until_the_next_load():
    """An order loads within the hour and is read from the next midnight on: order 3 does not see order 2."""
    w = Warehouse.from_rows([order(1, ts(1, 9), 7), order(2, ts(3, 9), 7), order(3, ts(3, 20), 7)], [])
    sql = """SELECT o.order_id, count(h.order_id) AS value FROM orders o
             LEFT JOIN order_history h ON h.ship_address_id = o.ship_address_id GROUP BY o.order_id"""
    back, live = both(w, sql)
    assert back == [3, 3, 3]
    assert live == [0, 1, 1]


def test_an_order_the_feature_leaves_out_is_missing_in_both(wh):
    back, live = both(wh, "SELECT order_id, amount AS value FROM orders WHERE amount > 500")
    assert all(v != v for v in back + live)


def test_a_join_that_multiplies_rows_is_refused(wh):
    sql = "SELECT o.order_id, 1 AS value FROM orders o JOIN order_history h ON h.ship_address_id = o.ship_address_id"
    with pytest.raises(FeatureError, match="more than one row"):
        wh.backfill(sql)


@pytest.mark.parametrize("sql, says", [
    ("", "empty"),
    ("DROP TABLE orders", "one SELECT"),
    ("SELECT 1 AS order_id, 1 AS value; SELECT 2", "one SELECT"),
    ("SELECT order_id, value FROM read_csv('/etc/passwd')", "read_csv"),
    ("SELECT order_id, 1 AS value FROM '/etc/passwd'", "passwd"),
    ("SELECT order_id, 1 AS value FROM base_orders", "base_orders"),
    ("SELECT order_id, 1 AS value FROM memory.main.base_orders", "base_orders"),
    ("SELECT order_id, 1 AS value FROM orders WHERE order_id IN (SELECT order_id FROM base_orders)", "base_orders"),
    ("WITH x AS (SELECT * FROM duckdb_settings()) SELECT 1 AS order_id, 1 AS value FROM x", "duckdb_settings"),
    ("SELECT order_id, getvariable('d') AS value FROM orders", "getvariable"),
    ("SELECT order_id, epoch(now()) AS value FROM orders", "now"),
    ("SELECT order_id, date_diff('day', ordered_at, current_date) AS value FROM orders", "current_date"),
    ("SELECT order_id, random() AS value FROM orders", "random"),
    ("SELECT order_id, amount FROM orders", "value"),
    ("SELECT order_id, 'x' AS value FROM orders", "number"),
    ("SELECT order_id, nope AS value FROM orders", "nope"),
    ("SELECT order_id amount value FROM", "syntax"),
    ("SELECT 99 AS order_id, 1 AS value", "not in"),
])
def test_sql_that_cannot_be_a_feature_is_refused_in_words(wh, sql, says):
    with pytest.raises(FeatureError, match=f"(?i){says}"):
        wh.backfill(sql)


def test_a_with_clause_and_comments_are_fine(wh):
    sql = f"-- history\nWITH bad AS (SELECT * FROM chargebacks) {BY_LOAD.replace('JOIN chargebacks', 'JOIN bad')};"
    assert both(wh, sql) == ([0, 0, 0, 1, 0], [0, 0, 0, 1, 0])


def test_a_query_that_runs_away_is_stopped_and_the_next_one_works(wh):
    wh.seconds = 0.3
    many = ", ".join(f"orders a{i}" for i in range(16))
    with pytest.raises(FeatureError, match="stopped"):
        wh.backfill(f"SELECT a0.order_id, count(*) AS value FROM {many} GROUP BY a0.order_id")
    wh.seconds = 20
    assert list(wh.backfill(BY_LOAD)) == [0, 0, 0, 1, 0]


def test_a_past_order_is_not_scored_again_with_what_loaded_later(wh):
    """On Mar 30 the query returns order 1 as well, now with its chargeback. Order 1 was decided on Mar 2."""
    assert both(wh, "SELECT order_id, 1 AS value FROM chargebacks")[0][0] == 1
    assert np.isnan(wh.replay("SELECT order_id, 1 AS value FROM chargebacks")).all()


def test_same_day_orders_that_share_only_an_amount_are_caught_too():
    """No buyer, device or address in common. A count per day and amount still reads orders placed later that day."""
    w = Warehouse.from_rows([order(i, ts(2 + i // 40, i % 24), 100 + i) for i in range(1, 81)], [])
    sql = "SELECT order_id, count(*) OVER (PARTITION BY cutoff_at, amount) AS value FROM orders"
    back, now = both(w, sql)
    assert sum(a != b for a, b in zip(back, now, strict=True)) > 70


def test_a_join_that_multiplies_every_order_is_stopped_before_it_fills_the_memory(wh, monkeypatch):
    asked = []
    unique = np.unique
    monkeypatch.setattr(np, "unique", lambda x, **k: asked.append(len(x)) or unique(x, **k))
    with pytest.raises(FeatureError, match="more than one row"):
        wh.backfill("SELECT o.order_id, 1 AS value FROM orders o, orders a, orders b, orders c")
    assert max(asked) <= 6


def test_deep_nesting_is_answered_without_database_settings(wh):
    with pytest.raises(FeatureError, match="nested too deeply"):
        wh.backfill("SELECT order_id, " + "+".join(["1"] * 1500) + " AS value FROM orders")
