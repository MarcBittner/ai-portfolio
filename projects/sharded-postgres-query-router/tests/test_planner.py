import pytest

from shardrouter.cases import CASES
from shardrouter.data import shard_of
from shardrouter.planner import plan


def test_shard_hash_is_stable_and_nests_for_powers_of_two():
    for k in range(1000, 1200):
        assert shard_of(k, 2) == shard_of(k, 4) % 2 == shard_of(k, 8) % 2


def test_point_query_is_direct_to_the_right_shard():
    p = plan("SELECT * FROM orders WHERE customer_id = 1042", 4)
    assert p.kind == "direct" and p.shards == [shard_of(1042, 4)]


def test_in_list_prunes_fanout():
    p = plan("SELECT COUNT(*) FROM orders WHERE customer_id IN (1003, 1004)", 8)
    assert p.kind == "scatter" and len(p.shards) <= 2


def test_avg_becomes_sum_and_count_partials():
    p = plan("SELECT region, AVG(amount) AS a FROM orders GROUP BY region", 4)
    assert "SUM(amount)" in p.scatter_sql and "COUNT(amount)" in p.scatter_sql
    assert "AVG" not in p.merge_sql.upper()


def test_count_distinct_adds_the_column_to_the_shard_grouping():
    p = plan("SELECT region, COUNT(DISTINCT customer_id) FROM orders GROUP BY region", 4)
    assert "GROUP BY region, customer_id" in p.scatter_sql.replace("\n", " ")


@pytest.mark.parametrize("sql,kind", [
    ("UPDATE orders SET status = 'x' WHERE region = 'EU'", "blocked"),
    ("DELETE FROM orders", "blocked"),
    ("UPDATE orders SET status = 'x' WHERE customer_id = 1042", "direct"),
    ("DROP TABLE orders", "blocked"),
    ("SELECT * FROM secrets", "blocked"),
    ("SELEC nonsense", "blocked"),
    ("SELECT * FROM orders a JOIN orders b ON a.region = b.region", "rewrite"),
    ("SELECT STDDEV(amount) FROM orders", "rewrite"),
    ("SELECT region FROM orders GROUP BY substr(region, 1, 1)", "rewrite"),
])
def test_classes(sql, kind):
    assert plan(sql, 4).kind == kind


def test_insert_routes_by_key_and_multi_shard_insert_is_blocked():
    one = plan("INSERT INTO orders (order_id, customer_id) VALUES (1, 1042)", 4)
    assert one.kind == "direct" and not one.executes
    keys = [k for k in range(1000, 1010) if shard_of(k, 4) != shard_of(1000, 4)][:1] + [1000]
    two = plan("INSERT INTO orders (order_id, customer_id) VALUES "
               f"(1, {keys[0]}), (2, {keys[1]})", 4)
    assert two.kind == "blocked"
    assert plan("INSERT INTO orders (order_id) VALUES (1)", 4).kind == "blocked"


def test_every_guided_case_gets_its_expected_class():
    for c in CASES:
        kind = plan(c.sql, 4).kind
        want = "rewrite" if c.expect == "rewrite_none" else c.expect
        assert kind == want, c.id


def test_merge_output_keeps_the_original_group_column_names():
    p = plan("SELECT region, COUNT(*) AS n FROM orders GROUP BY region", 4)
    assert "g0 AS region" in p.merge_sql
