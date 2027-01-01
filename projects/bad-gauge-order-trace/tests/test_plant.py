"""The whole chain on the made-up plant: the traps in the data, the sum, and what is really true."""

import csv
from datetime import date

import pyarrow.parquet as pq
from deltalake import DeltaTable

from gaugetrace import app_data
from gaugetrace import plant as made_up


def rows(con, sql, params=None):
    return con.cursor().execute(sql, params).fetchall()


def test_parts_add_up_to_the_whole(plant, whole):
    for choice in ("last_good", "earliest", "likely"):
        w = plant.run(choice)["whole"]
        assert w["measured"] == (w["outside_doubt"] + w["cleared_on_paper"] + w["cleared_by_later_test"]
                                 + w["second_test"])
        assert w["measured"] == whole["whole"]["measured"]


def test_the_figures_for_joining_by_stand_name(whole):
    assert (whole["by_stand"]["wrong"], whole["by_stand"]["missed"]) == (40, 28)


def test_no_instrument_cleared_on_paper_is_outside_its_limit(built, plant):
    with (built[1] / "truth.csv").open() as f:
        truth = {(r["test_id"], int(r["point_pct"])): float(r["true_error_pct"]) for r in csv.DictReader(f)}
    verdicts = plant.classify(date(2026, 6, 30))
    cleared = [r for r in verdicts if r["category"] == "cleared_on_paper"]
    needed = [r for r in verdicts if r["category"] == "second_test"]
    assert len(cleared) > 1000
    for r in cleared:
        assert all(truth[r["test_id"], p] >= -r["limit_pct"] - 1e-6 for p in (50, 100)), r["serial"]
    # The rule is not idle: some of those it sends back really are outside their limit.
    assert any(truth[r["test_id"], p] < -r["limit_pct"] for r in needed for p in (50, 100))


def test_readings_in_bar_are_converted(plant):
    assert rows(plant.con, "select count(*) from readings where recorded_unit = 'bar'")[0][0] > 0
    worst = rows(plant.con, "select max(abs(r.device_value - r.gauge_value) / m.range_max) from readings r "
                            "join serials s using (serial) join models m using (model)")[0][0]
    assert worst < 0.03  # a value left in the other unit would be off by a factor of 14


def test_a_computer_left_on_summer_time_is_corrected(plant):
    assert rows(plant.con, "select distinct stand, date_trunc('week', tested_utc)::date from readings "
                           "where clock_ahead_hours <> 0") == [("T3", date(2026, 11, 2))]
    changed = rows(plant.con, """
        select count(distinct test_id) from readings r
        join gauge_log a on a.stand = r.stand and r.tested_utc >= a.from_utc and r.tested_utc < a.to_utc
        join gauge_log b on b.stand = r.stand
         and r.tested_utc + interval (r.clock_ahead_hours) hour >= b.from_utc
         and r.tested_utc + interval (r.clock_ahead_hours) hour < b.to_utc
        where a.gauge <> b.gauge""")[0][0]
    assert changed > 0  # uncorrected, these would be pinned on the wrong gauge


def test_a_reading_sent_twice_counts_once(built, plant):
    sql = "select count(*) - count(distinct (test_id, point_pct)) from "
    assert rows(plant.con, sql + "read_parquet($p)",
                {"p": str(built[0] / "delta" / "raw" / "readings" / "*.parquet")})[0][0] > 0
    assert rows(plant.con, sql + "readings")[0][0] == 0


def test_returned_instruments_have_two_lives_and_two_orders(plant):
    two = rows(plant.con, "select count(*) from (select serial from shipment_lines l join shipments s "
                          "using (shipment_id) group by serial having count(distinct life) = 2 "
                          "and count(distinct order_no) = 2)")[0][0]
    assert two > 10


def test_one_order_in_two_shipments(plant, whole):
    split = {o for (o,) in rows(plant.con, "select order_no from shipments group by order_no "
                                           "having count(*) = 2")}
    assert split & {o["order_no"] for o in whole["orders"]}


def test_what_blocks_no_order_is_listed_apart(whole):
    assert whole["apart"]["shelf"] > 0
    assert whole["apart"]["no_order"] > 0
    assert whole["apart"]["distributor_orders"] > 0
    assert whole["whole"]["cleared_by_later_test"] > 0


def test_orders_with_the_customer_come_first(whole):
    states = [o["state"] for o in whole["orders"]]
    rank = ["with the customer", "on the way", "not shipped yet"]
    assert states == sorted(states, key=rank.index)
    assert states[0] == "with the customer" and states[-1] != "with the customer"


def test_the_start_is_found_and_the_range_holds_the_true_day(plant):
    verdict, dates = plant.since()
    assert verdict.kind == "found"
    assert dates["last_good"] < dates["earliest"] <= made_up.TRUE_START
    assert dates["earliest"] <= dates["likely"]
    assert abs((dates["likely"] - made_up.TRUE_START).days) <= 14


def test_the_report_as_sent_is_still_in_the_old_version(built, plant, tmp_path):
    path = str(built[0] / "delta" / "cleaned" / "readings")
    old, new = DeltaTable(path, version=0), DeltaTable(path)
    assert new.version() == 1
    assert "doubted" not in old.to_pyarrow_table(engine="datafusion").column_names
    assert "doubted" in new.to_pyarrow_table(engine="datafusion").column_names
    # Read the old version afresh and compute the report from it alone.
    (tmp_path / "parquet").mkdir()
    for file in (built[0] / "parquet").glob("*.parquet"):
        (tmp_path / "parquet" / file.name).symlink_to(file)
    pq.write_table(old.to_pyarrow_table(engine="datafusion"), tmp_path / "parquet" / "old_version.parquet")
    again = app_data.reports(app_data.connect(tmp_path), "old_version", doubted=[])
    sent = DeltaTable(str(built[0] / "delta" / "ready" / "reports_sent")).to_pyarrow_table(engine="datafusion").to_pylist()[0]
    assert again == sent == plant.facts["reports_sent"]


def test_the_doubt_changes_both_reports(whole):
    sent, now = whole["reports"]["as_sent"], whole["reports"]["now"]
    assert now["passed_first"] < sent["passed_first"]
    assert now["on_time"] < sent["on_time"]
