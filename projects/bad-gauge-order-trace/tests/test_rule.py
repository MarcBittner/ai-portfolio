"""The rule, on a few hand-made rows: which tests does a gauge that reads low put in doubt?"""

from datetime import date, datetime

import duckdb
import pytest

from gaugetrace import trace

GAUGE, SPARE = "RG-03", "RG-07"
SINCE = datetime(2026, 7, 1)
LOAN_FROM, LOAN_TO = datetime(2026, 9, 7, 12), datetime(2026, 9, 15, 12)
END = datetime(2027, 1, 1)
# Found reading low by 0.30 % of reading, uncertainty 0.02 % of reading.
LOW, UNC = 0.30, 0.02


def plant(tests, returns_life=(), shipments=()):
    """tests: (test_id, serial, life, stand, at, err50, err100); err in % of range, None = not taken."""
    con = duckdb.connect()
    con.execute("create table models(model varchar, unit varchar, range_max double, limit_pct double)")
    con.execute("insert into models values ('M', 'psi', 200, 0.5)")
    con.execute("create table serials(serial varchar, model varchar)")
    con.execute(
        "create table readings(test_id varchar, serial varchar, life int, stand varchar, tested_utc timestamp,"
        " point_pct int, gauge_value double, device_value double)"
    )
    seen = set()
    for test_id, serial, life, stand, at, e50, e100 in tests:
        if serial not in seen:
            con.execute("insert into serials values (?, 'M')", [serial])
            seen.add(serial)
        for point, err in ((50, e50), (100, e100)):
            if err is not None:
                gauge = 200 * point / 100
                con.execute(
                    "insert into readings values (?,?,?,?,?,?,?,?)",
                    [test_id, serial, life, stand, at, point, gauge, gauge + err * 200 / 100],
                )
    con.execute("create table gauge_log(gauge varchar, stand varchar, from_utc timestamp, to_utc timestamp)")
    log = [
        (GAUGE, "T3", SINCE, LOAN_FROM), (SPARE, "T3", LOAN_FROM, LOAN_TO), (GAUGE, "T3", LOAN_TO, END),
        ("RG-05", "T5", SINCE, LOAN_FROM), (GAUGE, "T5", LOAN_FROM, LOAN_TO), ("RG-05", "T5", LOAN_TO, END),
    ]
    con.executemany("insert into gauge_log values (?,?,?,?)", log)
    con.execute("create table orders(order_no varchar, customer varchar, buyer_kind varchar)")
    con.execute("insert into orders values ('SO-1', 'A', 'end user'), ('SO-2', 'B', 'distributor')")
    con.execute("create table shipments(shipment_id varchar, order_no varchar, shipped_on date, delivered_on date)")
    con.execute("create table shipment_lines(shipment_id varchar, serial varchar, life int)")
    for i, (serial, life, order_no, delivered) in enumerate(shipments):
        con.execute("insert into shipments values (?,?,?,?)", [f"SH-{i}", order_no, date(2026, 10, 1), delivered])
        con.execute("insert into shipment_lines values (?,?,?)", [f"SH-{i}", serial, life])
    return con


def run(con, since=SINCE, join="gauge"):
    rows = trace.classify(con, gauge=GAUGE, home_stand="T3", since=since, last_good=SINCE,
                          low=LOW, uncertainty=UNC, join=join)
    return {(r["serial"], r["life"]): r for r in rows}


def test_follows_the_gauge_not_the_stand():
    con = plant([
        ("t1", "S-spare", 1, "T3", datetime(2026, 9, 9), -0.4, -0.4),
        ("t2", "S-lent", 1, "T5", datetime(2026, 9, 9), -0.4, -0.4),
    ])
    assert set(run(con)) == {("S-lent", 1)}
    assert set(run(con, join="stand")) == {("S-spare", 1)}


def test_gauge_period_includes_its_start_and_not_its_end():
    con = plant([
        ("t1", "S-at-start", 1, "T5", LOAN_FROM, 0.0, 0.0),
        ("t2", "S-at-end", 1, "T5", LOAN_TO, 0.0, 0.0),
    ])
    assert set(run(con)) == {("S-at-start", 1)}


def test_a_gauge_reading_low_makes_instruments_look_high():
    # Worst case the true error is reading - (0.30 + 0.02) at the 100 % point; limit is -0.5.
    con = plant([
        ("t1", "S-looks-high", 1, "T3", datetime(2026, 8, 1), 0.2, 0.45),
        ("t2", "S-looks-low", 1, "T3", datetime(2026, 8, 1), -0.1, -0.25),
        ("t3", "S-edge", 1, "T3", datetime(2026, 8, 1), 0.0, -0.17),
    ])
    got = {k[0]: v["category"] for k, v in run(con).items()}
    assert got == {"S-looks-high": "cleared_on_paper", "S-looks-low": "second_test", "S-edge": "cleared_on_paper"}


def test_share_of_range_not_of_reading():
    # At half range a gauge low by 0.32 % of reading is only 0.16 % of range.
    con = plant([("t1", "S", 1, "T3", datetime(2026, 8, 1), -0.33, 0.0)])
    assert run(con)[("S", 1)]["category"] == "cleared_on_paper"


def test_before_the_doubted_day_is_outside():
    con = plant([("t1", "S", 1, "T3", datetime(2026, 8, 1), -0.4, -0.4)])
    assert run(con, since=datetime(2026, 9, 1))[("S", 1)]["category"] == "outside_doubt"


@pytest.mark.parametrize(
    ("at", "err50", "err100", "expected"),
    [
        (datetime(2026, 10, 1), -0.1, -0.1, "cleared_by_later_test"),
        (datetime(2026, 10, 1), -0.1, None, "second_test"),  # incomplete
        (datetime(2026, 10, 1), -0.1, -0.9, "second_test"),  # did not pass
        (datetime(2026, 7, 15), -0.1, -0.1, "second_test"),  # earlier, so it says nothing
    ],
)
def test_only_a_later_and_complete_second_test_clears(at, err50, err100, expected):
    con = plant([
        ("t1", "S", 1, "T3", datetime(2026, 8, 1), -0.4, -0.4),
        ("t2", "S", 1, "T5", at, err50, err100),
    ])
    assert run(con)[("S", 1)]["category"] == expected


def test_a_repaired_instrument_has_two_lives_and_two_orders():
    con = plant(
        [
            ("t1", "S", 1, "T5", datetime(2026, 8, 1), 0.0, 0.0),
            ("t2", "S", 2, "T3", datetime(2026, 10, 1), -0.4, -0.4),
        ],
        shipments=[("S", 1, "SO-1", date(2026, 8, 9)), ("S", 2, "SO-2", None)],
    )
    rows = run(con)
    assert set(rows) == {("S", 2)}
    assert rows[("S", 2)]["order_no"] == "SO-2"
    assert rows[("S", 2)]["category"] == "second_test"


def test_shelf_and_missing_order_are_told_apart():
    con = plant(
        [
            ("t1", "S-shelf", 1, "T3", datetime(2026, 8, 1), -0.4, -0.4),
            ("t2", "S-lost", 1, "T3", datetime(2026, 8, 1), -0.4, -0.4),
        ],
        shipments=[("S-lost", 1, "SO-404", date(2026, 8, 9))],
    )
    got = {k[0]: v["place"] for k, v in run(con).items()}
    assert got == {"S-shelf": "shelf", "S-lost": "no_order"}
