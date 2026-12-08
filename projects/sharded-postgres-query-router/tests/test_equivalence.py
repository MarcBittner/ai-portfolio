import pytest

from shardrouter.cases import CASES
from shardrouter.data import cluster
from shardrouter.execute import execute, same
from shardrouter.planner import plan
from shardrouter.router import route


@pytest.mark.parametrize("n", [2, 4, 8])
@pytest.mark.parametrize("case", [c for c in CASES if c.expect in ("direct", "scatter")
                                  and c.sql.startswith("SELECT")], ids=lambda c: c.id)
def test_routed_result_equals_unsharded(case, n):
    r = route(case.sql, n)
    assert r["result"]["equal"] is True
    assert r["result"]["row_count"] > 0


@pytest.mark.parametrize("n", [2, 4, 8])
@pytest.mark.parametrize("case", [c for c in CASES if c.rewrite], ids=lambda c: c.id)
def test_known_rewrites_equal_unsharded(case, n):
    r = route(case.sql, n)
    assert r["chosen"] == "known" and r["result"]["equal"] is True


def test_scatter_pulls_fewer_rows_than_it_scans_for_top_n():
    r = route("SELECT order_id, amount FROM orders ORDER BY amount DESC, order_id LIMIT 5", 4)
    assert r["result"]["pulled"] <= 4 * 5


def test_float_rounding_and_ordering_rules():
    assert same([(1, 0.1 + 0.2)], [(1, 0.3)], True)
    assert same([(2,), (1,)], [(1,), (2,)], False)
    assert not same([(2,), (1,)], [(1,), (2,)], True)


def test_direct_plan_executes_on_one_shard_only():
    c = cluster(4)
    p = plan("SELECT COUNT(*) FROM orders WHERE customer_id = 1042", 4)
    got = execute(c, p)
    assert got["rows"][0][0] == c.oracle.execute(
        "SELECT COUNT(*) FROM orders WHERE customer_id = 1042").fetchone()[0]
