"""Each kind of test against rows that can be counted by eye."""
from datetime import date

import duckdb
import pytest

from noticing.checks import State, Test, Wrong, check_names, failures

TODAY = date(2027, 1, 4)


@pytest.fixture(scope="module")
def con():
    c = duckdb.connect()
    c.execute("""
        create schema old; create schema now;
        create table old.pay (id int, county varchar, amount int, sent date);
        insert into old.pay values (1,'001',10,'2026-12-28'),(2,'001',20,'2026-12-28'),(3,'002',30,'2026-12-28'),(4,'002',40,'2026-12-28');
        create table now.pay as select * from old.pay;
        update now.pay set sent = '2027-01-04' where county = '001';
        insert into now.pay values (4,'002',40,'2026-12-28'),(5,'1',null,'2027-01-04');
        create table now.sheet (county varchar, amount int);
        insert into now.sheet values ('001',30),('002',70),('1',0);
    """)
    return c


STATE = State("now", "old", TODAY, {"pay": {"id": "INTEGER", "county": "VARCHAR", "amount": "INTEGER", "sent": "DATE"},
                                    "sheet": {"county": "VARCHAR", "amount": "INTEGER"}})


@pytest.mark.parametrize(("kind", "column", "args", "wrong"), [
    ("not_null", "amount", {}, 1),
    ("not_null", "id", {}, 0),
    ("unique", "id", {}, 1),                                                       # 4 twice
    ("accepted_values", "county", {"values": ("001", "002")}, 1),                  # '1'
    ("relationships", "county", {"to": "sheet", "field": "county"}, 0),
    ("dbt_utils.unique_combination_of_columns", None, {"combination_of_columns": ("id", "county")}, 1),
    ("dbt_utils.accepted_range", "amount", {"min_value": 15}, 1),                  # 10
    ("dbt_utils.accepted_range", "amount", {"min_value": 15, "max_value": 35}, 3),  # 10, 40, 40
    ("dbt_utils.not_null_proportion", "amount", {"at_least": 0.8}, 0),             # 5 of 6
    ("dbt_utils.not_null_proportion", "amount", {"at_least": 0.9}, 1),
    ("dbt_expectations.expect_column_value_lengths_to_equal", "county", {"value": 3}, 1),
    ("dbt_utils.recency", None, {"field": "sent", "datepart": "day", "interval": 2}, 0),
    ("dbt_utils.recency", None, {"field": "sent", "datepart": "day", "interval": 2, "group_by_columns": ("county",)}, 1),  # 002 is a week old
    ("row_count_change", None, {"max_percent": 50}, 0),                            # 4 to 6 rows
    ("row_count_change", None, {"max_percent": 49}, 1),
    ("row_count_change", None, {"max_percent": 50, "group_by": ("county",)}, 1),   # county '1' is new, 002 went 2 to 3
    ("matches_total", "amount", {"to": "sheet", "field": "amount"}, 1),            # 140 against 100
    ("matches_total", "amount", {"to": "sheet", "field": "amount", "by": ("county",)}, 1),  # 002: 110 against 70
    ("matches_total", "amount", {"to": "sheet", "field": "amount", "max_percent": 40}, 0),
])
def test_what_each_kind_counts(con, kind, column, args, wrong):
    t = Test(kind, "pay", column, tuple(args.items()))
    check_names(t, STATE.columns)
    assert failures(con, t, STATE) == wrong


def test_a_group_that_disappears_counts_as_a_change(con):
    con.execute("create schema gone; create table gone.pay as select * from old.pay where county = '001'")
    t = Test("row_count_change", "pay", None, (("max_percent", 90), ("group_by", ("county",))))
    assert failures(con, t, State("gone", "old", TODAY)) == 1


@pytest.mark.parametrize("bad", [
    Test("not_null", "pay", 'id" is null; drop table old.pay; --'),
    Test("not_null", "nowhere", "id"),
    Test("dbt_utils.accepted_range", "pay", "county", (("min_value", 1),)),
    Test("dbt_utils.recency", "pay", None, (("datepart", "day"), ("field", "id"), ("interval", 1))),
])
def test_names_that_do_not_exist_never_reach_the_database(bad):
    with pytest.raises(Wrong):
        check_names(bad, STATE.columns)
