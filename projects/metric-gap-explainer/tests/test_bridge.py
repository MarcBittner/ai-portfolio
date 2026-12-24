"""Every number here was worked out by hand on three members; the sums are in the comments."""

import pytest

from metricgap import bridge, sqlmodel
from metricgap.engine import Engine
from metricgap.sqlmodel import Unsupported

SETTLED = "p.status = 'SETTLED'"
FIRST_DAY = "AND c.start_date <= DATE '2026-03-01' AND c.end_date >= DATE '2026-03-01'"


def report(status=SETTLED, cover=FIRST_DAY, join="LEFT", date="purchased_on", extra=""):
    return f"""
    WITH spend AS (
      SELECT p.member_id, SUM(p.amount) AS spent FROM silver.card_purchases p
      WHERE {status} AND p.{date} >= DATE '2026-03-01' AND p.{date} < DATE '2026-04-01' {extra}
      GROUP BY p.member_id),
    funded AS (
      SELECT a.member_id, SUM(a.funded) AS funded FROM silver.allowances a
      WHERE a.benefit_month = DATE '2026-03-01' GROUP BY a.member_id)
    SELECT c.plan_id, 100.0 * SUM(s.spent) / SUM(f.funded) AS utilization
    FROM funded f JOIN silver.coverage c ON c.member_id = f.member_id {cover}
    {join} JOIN spend s ON s.member_id = f.member_id
    GROUP BY c.plan_id"""


@pytest.fixture(scope="module")
def tiny():
    """Three members of one plan, 100 dollars each. Member 1 changed tier on 16 March, so has two coverage rows."""
    e = Engine(empty=True)
    e.fill("plans", [("P", "Plan P", 15.0)])
    e.fill("coverage", [(1, "P", "basic", "2026-01-01", "2026-03-15"), (1, "P", "plus", "2026-03-16", "2026-12-31"),
                        (2, "P", "basic", "2026-01-01", "2026-12-31"), (3, "P", "basic", "2026-01-01", "2026-12-31")])
    e.fill("allowances", [(m, "2026-03-01", "grocery", 100) for m in (1, 2, 3)])
    e.fill("card_purchases", [(1, 1, "grocery", "2026-03-05", "2026-03-06", 50, "SETTLED"),
                              (2, 2, "grocery", "2026-03-30", "2026-04-01", 30, "PENDING")])
    return e


def read(e, sql):
    return sqlmodel.parse(sql, e)


def value(e, sql):
    return e.measure(read(e, sql)).total


def test_the_reports_give_the_numbers_worked_out_by_hand(tiny):
    assert value(tiny, report()) == pytest.approx(50 / 300 * 100)
    # Member 1 is matched twice: 50 + 50 spent, 100 + 100 + 100 + 100 funded.
    assert value(tiny, report(cover="")) == pytest.approx(25)
    assert value(tiny, report(status="p.status IN ('SETTLED', 'PENDING')")) == pytest.approx(80 / 300 * 100)
    # Only member 1 bought something: 50 of 100.
    assert value(tiny, report(join="INNER")) == pytest.approx(50)


def test_each_difference_gets_its_fair_share_and_the_shares_add_up(tiny):
    a = read(tiny, report(cover=""))
    b = read(tiny, report(status="p.status IN ('SETTLED', 'PENDING')"))
    result = bridge.explain(a, b, tiny)
    # Start 25, only pending added 130/400 = 32.5, only coverage fixed 16.667, both 26.667.
    # Pending: average of 32.5 - 25 and 26.667 - 16.667 = 8.75. Coverage: average of -8.333 and -5.833 = -7.083.
    shares = {s.key: s.total for s in result.steps}
    assert shares["spend.where.status"] == pytest.approx(8.75)
    assert shares["join.coverage.on"] == pytest.approx(-7.083333)
    assert result.start.total + sum(shares.values()) == pytest.approx(result.end.total)
    assert result.steps[0].plans["P"] == pytest.approx(result.steps[0].total)


def test_layout_aliases_order_and_names_are_not_differences(tiny):
    other = """
    with money as (select member_id, sum(funded) as total from silver.allowances
                   where DATE '2026-03-01' = benefit_month group by 1),
    used as (select x.member_id, sum(x.amount) as amt from silver.card_purchases x
             where x.purchased_on < DATE '2026-04-01' and x.status in ('SETTLED')
             and x.purchased_on >= DATE '2026-03-01' group by x.member_id)
    select cov.plan_id, 100.0 * sum(used.amt) / sum(money.total) as pct
    from money inner join silver.coverage as cov on money.member_id = cov.member_id
      and cov.end_date >= DATE '2026-03-01' and cov.start_date <= DATE '2026-03-01'
    left join used using (member_id) group by cov.plan_id order by 1"""
    assert bridge.differences(read(tiny, report()), read(tiny, other)) == []


def test_between_and_two_comparisons_are_the_same_filter(tiny):
    between = report().replace("p.purchased_on >= DATE '2026-03-01' AND p.purchased_on < DATE '2026-04-01'",
                               "p.purchased_on BETWEEN DATE '2026-03-01' AND DATE '2026-03-31'")
    assert "BETWEEN" in between
    assert bridge.differences(read(tiny, report()), read(tiny, between)) == []


def test_a_filter_with_or_keeps_its_brackets(tiny):
    # Up to 9 March only member 1 bought: 50 of 300. Without brackets member 2's 30 dollars of 30 March come in.
    sql = report(status="(p.amount > 10 OR p.status = 'NONE')").replace("2026-04-01", "2026-03-10")
    assert value(tiny, sql) == pytest.approx(50 / 300 * 100)


def test_a_date_window_moves_as_one_difference(tiny):
    found = bridge.differences(read(tiny, report()), read(tiny, report(date="posted_on")))
    assert [d.key for d in found] == ["spend.where.period"]


def test_the_same_filter_in_two_places_is_one_difference(tiny):
    a = report(extra="AND p.wallet <> 'transport'").replace(
        "a.benefit_month = DATE '2026-03-01'", "a.benefit_month = DATE '2026-03-01' AND a.wallet <> 'transport'")
    assert [d.key for d in bridge.differences(read(tiny, report()), read(tiny, a))] == ["funded.where.wallet"]


def test_a_join_that_repeats_a_summed_row_is_found_and_counted(tiny):
    found = tiny.repeats(read(tiny, report(cover="")))
    assert [(r.relation, r.rows, r.repeated) for r in found] == [("coverage", 1, ["funded"])]
    assert tiny.repeats(read(tiny, report())) == []


def test_a_join_that_adds_rows_nobody_sums_is_harmless(tiny):
    sql = """SELECT c.plan_id, SUM(p.amount) AS v FROM silver.coverage c
             JOIN silver.card_purchases p ON p.member_id = c.member_id
             AND p.purchased_on BETWEEN c.start_date AND c.end_date GROUP BY c.plan_id"""
    assert tiny.repeats(read(tiny, sql)) == []


@pytest.mark.parametrize("sql, reason", [
    ("", "Paste a query"),
    ("DROP TABLE silver.coverage", "Only a SELECT"),
    ("SELECT 1; SELECT 2", "one query"),
    ("SELECT plan_id FROM", "syntax error"),
    ("SELECT plan_id, 1 AS v FROM read_csv('/etc/passwd') GROUP BY 1", "only reads the tables"),
    ("SELECT plan_id, count(*) AS v FROM silver.secrets GROUP BY 1", "no table silver.secrets"),
    ("SELECT plan_id, count(*) AS v FROM silver.coverage GROUP BY 1 UNION SELECT 'x', 1", "UNION"),
    ("SELECT plan_id, count(*) AS v FROM silver.coverage GROUP BY 1 LIMIT 3", "LIMIT"),
    ("SELECT plan_id, count(*) AS v FROM silver.coverage GROUP BY 1 HAVING count(*) > 1", "HAVING"),
    ("SELECT plan_id, count(nope) AS v FROM silver.coverage GROUP BY 1", "nope"),
    ("SELECT plan_id FROM silver.coverage GROUP BY 1", "plan_id and one number"),
    ("SELECT tier, count(*) AS v FROM silver.coverage GROUP BY 1", "plan_id and one number"),
    ("SELECT c.plan_id, count(*) AS v FROM silver.coverage c JOIN silver.coverage d ON c.member_id = d.member_id "
     "GROUP BY 1", "twice"),
    ("SELECT plan_id, (SELECT 1) + count(*) AS v FROM silver.coverage GROUP BY 1", "query inside an expression"),
    ("SELECT plan_id, sum(count(*)) OVER () AS v FROM silver.coverage GROUP BY 1", "window"),
])
def test_what_it_cannot_read_is_refused_with_the_reason(tiny, sql, reason):
    with pytest.raises(Unsupported, match=reason):
        read(tiny, sql)


def test_a_query_that_never_ends_is_stopped():
    e = Engine()
    sql = """SELECT c.plan_id, count(*) AS v FROM silver.coverage c JOIN silver.allowances a ON 1 = 1
             JOIN silver.card_purchases p ON p.amount > a.funded - 1000 GROUP BY c.plan_id"""
    with pytest.raises(Unsupported, match="seconds"):
        e.measure(read(e, sql), limit=0.3)
    assert e.measure(read(e, report())).total > 0
