"""She must not come back, the second look must catch a planted fault, and a kept sale must not lead back."""
import itertools

import pytest

from guestcheck import engine

NORA = "R-2027-001"


def test_delete_takes_four_tickets_and_leaves_no_trace():
    got = engine.run(NORA, "delete")
    assert (got.before["tickets"] - got.after["tickets"], got.found_places) == (4, [])


@pytest.mark.parametrize("choice", ["code", "cut"])
def test_holding_choices_keep_the_number(choice):
    got = engine.run(NORA, choice)
    assert got.before["tickets"] == got.after["tickets"]


def test_code_can_be_made_again_from_her_email():
    assert engine.run(NORA, "code").found_places


def test_cut_costs_one_returning_guest_that_month():
    got = engine.run(NORA, "cut")
    assert got.after["returning"] == got.before["returning"] - 1


@pytest.mark.parametrize("fault", ["skip_bronze", "skip_extract", "skip_door"])
@pytest.mark.parametrize("choice", ["delete", "cut"])
def test_a_planted_fault_turns_the_answer(fault, choice):
    assert engine.run(NORA, choice, faults={fault}).found_places


def test_incremental_refresh_leaves_her_in_the_extract():
    got = engine.run(NORA, "delete")
    assert got.extract_after_incremental > 0
    assert got.extract_after_full == 0


def test_places_the_catalog_does_not_know():
    got = engine.run(NORA, "delete")
    assert {m["column"] for m in got.missing} == {"service.guest_notes.note", "reporting.show_followups.contact_email"}


def test_the_list_stops_her_line_the_next_night():
    assert engine.run(NORA, "delete").stopped == 1
    assert engine.run(NORA, "delete", faults={"skip_door"}).stopped == 0


def test_the_day_is_made_coarser_only_where_few_orders_share_it():
    assert [k["level"] for k in engine.run(NORA, "cut").kept] == ["day", "month"]


def test_open_refund_stays_locked_and_in_no_report():
    got = engine.run("R-2027-013", "cut")
    rows = got.wh.rows("select order_no, reason, look_again from privacy.locked_open_refunds")
    assert [r[0] for r in rows] == ["A-71020"] and rows[0][1] and rows[0][2]
    assert got.wh.rows("select * from gold.gold_guest_sales where guest_email = 'ines.marlow@example.com'") == []


@pytest.mark.parametrize("request_no", ["R-2027-001", "R-2027-021", "R-2027-010", "R-2027-013"])
def test_a_kept_sale_joins_to_five_orders_or_more(request_no):
    got = engine.run(request_no, "cut")
    kept = got.wh.rows("select show_id, price_type, tickets, bought_period from privacy.untied_sales")
    assert kept
    original = got.original_file
    period = {"day": lambda d: d.strftime("%Y-%m-%d"), "week": lambda d: f"week {d.isocalendar().year}-{d.isocalendar().week:02d}",
              "month": lambda d: d.strftime("%Y-%m"), "any": lambda d: ""}
    for row in kept:
        values = dict(zip(("show_id", "price_type", "tickets", "bought_period"), row))
        columns = list(values)
        for size in range(1, len(columns) + 1):
            for subset in itertools.combinations(columns, size):
                orders = set()
                for line in original:
                    periods = {f(line["bought_at"]) for f in period.values()}
                    ok = all(values[c] in periods if c == "bought_period" else line[c] == values[c] for c in subset)
                    if ok and line["status"] != "refunded":
                        orders.add(line["order_no"])
                assert len(orders) >= 5, (subset, values)
    columns = [r[0] for r in got.wh.rows(
        "select column_name from information_schema.columns where table_name = 'untied_sales'")]
    assert set(columns) == {"show_id", "price_type", "tickets", "bought_period"}


def test_record_holds_the_number_and_no_name():
    got = engine.run(NORA, "cut")
    text = got.record_csv()
    assert "R-2027-001" in text and "2027-02-18" in text
    for secret in ("Nora", "Velde", "nora.velde", "555-0134", "G-1001", "A-88213"):
        assert secret not in text
        assert all(secret not in s for s in got.sql)
