import pytest

from dbra import planner
from dbra.fleet import QUERIES


def test_new_query_is_a_sequential_scan_and_the_index_fixes_it():
    r = planner.recommend("q-orders-history")
    assert r["before"]["node"] == "Seq Scan"
    assert r["after"]["node"] == "Index Scan"
    assert r["columns"] == ["customer_id", "status", "created_at"]
    assert r["gain"] > 10_000 and not r["write_warning"]


@pytest.mark.parametrize("fp", ["q-orders-by-id", "q-payments-recent", "q-invoice-by-account"])
def test_healthy_queries_already_use_an_index_and_gain_little(fp):
    r = planner.recommend(fp)
    assert r["before"]["node"] != "Seq Scan" and r["gain"] < 10


def test_unknown_column_is_rejected():
    with pytest.raises(planner.PlanError):
        planner.evaluate_index("orders", QUERIES["q-orders-history"], ["nope"])


def test_leading_column_matters():
    q = QUERIES["q-orders-history"]
    assert planner.evaluate_index("orders", q, ["status", "customer_id"])["gain"] > 1000
    assert planner.evaluate_index("orders", q, ["created_at"])["already_covered_by"]
    assert not planner.evaluate_index("orders", q, ["merchant_id"])["uses_index"]


def test_ddl_is_concurrent():
    assert planner.ddl("orders", ["customer_id"]).startswith("CREATE INDEX CONCURRENTLY")
