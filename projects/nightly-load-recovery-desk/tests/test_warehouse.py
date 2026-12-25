"""Runs the sample night's SQL for real and compares with sums taken straight from the source tables."""
from decimal import Decimal

import pytest

from loaddesk import warehouse


def night(strategy, set_aside=True, now="2026-03-18T06:40", workers=2, accept=()):
    return warehouse.run(strategy, now, workers, set_aside, set(accept))


def rep(result, name):
    return next(r for r in result["reports"] if r["name"] == name)


def test_seeded_night_matches_the_row_counts_file():
    con = warehouse.build_night()
    q = lambda s: con.execute(s).fetchone()[0]
    day = "order_date = '2026-03-17'"
    assert q(f"select count(*) from erp.order_lines where {day}") == 2013
    assert q(f"select count(*) from raw.order_lines where {day}") == 412
    assert q("select count(*) from raw.shipments where load_date = '2026-03-17'") == 1721
    assert q("select count(*) from raw.distributor_costs where load_date = '2026-03-17'") == 671


def test_doing_nothing_publishes_wrong_reports():
    r = night("nothing")
    assert {x["name"]: x["right"] for x in r["reports"]} == {
        "open_backlog_report": False, "shipments_report": True, "daily_margin_report": False, "stock_report": False}


def test_clearing_the_red_tasks_counts_one_distributor_twice():
    r = night("red")
    con = warehouse.build_night()
    first = con.execute("select sum(unit_cost::decimal(12,2) * qty) from files.cost_lines join erp.order_lines "
                        "using (order_line_id) where file = 'fennimore.csv' and load_date = '2026-03-17' "
                        "and order_line_id in (select order_line_id from raw.order_lines)").fetchone()[0]
    assert first > 0
    assert r["doubled_rows"] == 671
    assert not rep(r, "daily_margin_report")["right"]
    assert not rep(r, "open_backlog_report")["right"]


def test_rerunning_everything_doubles_both_appends_and_sends_twice():
    r = night("all")
    assert r["doubled_rows"] == 671 + 1721
    assert r["files_sent"] == 2
    assert not rep(r, "shipments_report")["right"]


def test_plan_brings_every_report_back_to_the_source():
    r = night("plan")
    assert r["doubled_rows"] == 0 and r["files_sent"] == 1
    assert all(x["right"] and x["on_time"] for x in r["reports"])
    margin = rep(r, "daily_margin_report")
    assert margin["shown"] == margin["expected"]
    assert margin["shown"]["Lines without cost"] == "1"


def test_plan_with_the_bad_line_still_in_the_file_stops_only_that_chain():
    r = night("plan", set_aside=False)
    steps = {s["task"]: s for s in r["steps"]}
    assert steps["load_distributor_costs"]["status"] == "failed"
    assert "CALL" in steps["load_distributor_costs"]["error"]
    assert steps["stg_costs"]["status"] == steps["fct_order_margin"]["status"] == "skipped"
    assert steps["fct_open_backlog"]["status"] == "ok"
    margin = rep(r, "daily_margin_report")
    assert margin["held"] and margin["shown"] is None
    assert rep(r, "open_backlog_report")["right"] and rep(r, "stock_report")["right"]


def test_late_report_is_held_and_then_right():
    r = night("plan", now="2026-03-18T07:10", workers=1)
    backlog = rep(r, "open_backlog_report")
    assert backlog["right"] and not backlog["on_time"] and backlog["published"][11:16] == "08:07"
    assert rep(r, "daily_margin_report")["on_time"]


def test_accepting_a_short_count_leaves_backlog_wrong():
    r = night("plan", accept=["sync_erp_orders"])
    assert not rep(r, "open_backlog_report")["right"]


def test_two_runs_do_not_touch_each_other():
    a, b = night("all"), night("plan")
    assert night("plan") == b and night("all") == a


def test_unknown_strategy():
    with pytest.raises(KeyError):
        night("hope")


def test_source_totals_by_a_second_route():
    con = warehouse.build_night()
    lines = con.execute("select order_line_id, qty, unit_price from erp.order_lines "
                        "where order_date = '2026-03-17'").fetchall()
    revenue = sum(q * p for _, q, p in lines)
    shown = rep(night("plan"), "daily_margin_report")["shown"]["Revenue"]
    assert Decimal(shown.replace("$", "").replace(",", "")) == revenue.quantize(Decimal(1))
