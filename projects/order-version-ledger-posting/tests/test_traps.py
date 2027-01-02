import sqlite3

import pytest
from helpers import balance, billed, delivery, entries, fresh, send, xml

from orderpost import db, engine, night


def test_repeat_under_the_same_id():
    conn = fresh()
    assert send(conn)["state"] == "posted"
    assert send(conn)["state"] == "repeat"
    assert entries(conn) == 1


def test_repeat_under_a_new_id():
    conn = fresh()
    send(conn)
    assert send(conn, message_id="M-2")["state"] == "repeat"
    assert entries(conn) == 1


def test_older_version_after_a_newer_one():
    conn = fresh()
    send(conn, version=2)
    result = send(conn, message_id="M-2", version=1, lines=[("SC-1L", "BTL", 10, 4, "3.90")])
    assert result["state"] == "older"
    assert billed(conn) == 4173


def test_version_10_is_newer_than_version_9():
    conn = fresh()
    send(conn, version=9, lines=[("SC-1L", "BTL", 10, 6, "3.90")])
    assert send(conn, message_id="M-2", version=10)["state"] == "posted"
    assert billed(conn) == 4173


def test_same_order_number_at_two_sites_is_two_orders():
    conn = fresh()
    send(conn)
    assert send(conn, message_id="M-2", site="SOUTH", customer="C-201")["state"] == "posted"
    assert billed(conn, site="NORTH") == 4173 and billed(conn, site="SOUTH") == 4154


def test_same_version_with_other_content_waits_for_a_person():
    conn = fresh()
    send(conn)
    result = send(conn, message_id="M-2", lines=[("SC-1L", "BTL", 10, 9, "3.90")])
    assert (result["state"], result["reason"], result["waits_for"]) == ("waiting", "same_version_other_content", "person")
    assert billed(conn) == 4173


def test_order_before_its_customer_is_freed_by_the_next_try():
    conn = fresh()
    result = send(conn, customer="C-900", at="2027-01-03T20:00:00Z")
    assert (result["state"], result["reason"], result["waits_for"]) == ("waiting", "unknown_customer", "retry")
    db.add_customer(conn, "C-900", "Late Customer", 700)
    engine.retry_due(conn, "2027-01-03T20:06:00Z")
    assert billed(conn) == 4173


def test_after_the_third_try_it_waits_for_a_person():
    conn = fresh()
    send(conn, customer="C-900", at="2027-01-03T20:00:00Z")
    engine.retry_due(conn, "2027-01-03T23:00:00Z")
    row = engine.inbox_rows(conn)[0]
    assert (row["state"], row["tries"], row["waits_for"]) == ("waiting", 3, "person")
    db.add_customer(conn, "C-900", "Late Customer", 700)
    engine.retry_due(conn, "2027-01-04T08:00:00Z")
    assert entries(conn) == 0


def test_unknown_item_writes_a_confirm_bod_naming_field_and_value():
    conn = fresh()
    send(conn, lines=[("NOPE", "BTL", 1, 1, "1.00")])
    confirm = conn.execute("SELECT body FROM outbox").fetchone()[0]
    assert "ConfirmBOD" in confirm and "ItemID" in confirm and "NOPE" in confirm
    assert entries(conn) == 0 and conn.execute("SELECT count(*) FROM order_state").fetchone()[0] == 0


def test_partial_shipment_posts_the_difference():
    conn = fresh()
    send(conn, version=2, lines=[("SC-1L", "BTL", 10, 6, "3.90")])
    send(conn, message_id="M-2", version=3)
    assert entries(conn) == 2 and billed(conn) == 4173 and balance(conn, "5000") == 1800


def test_newest_first_posts_all_and_the_older_posts_nothing():
    conn = fresh()
    send(conn, version=3)
    assert send(conn, message_id="M-2", version=2, lines=[("SC-1L", "BTL", 10, 6, "3.90")])["state"] == "older"
    assert entries(conn) == 1 and billed(conn) == 4173


def test_entered_but_not_shipped_posts_nothing():
    conn = fresh()
    assert send(conn, lines=[("SC-1L", "BTL", 10, 0, "3.90")])["state"] == "entered"
    assert entries(conn) == 0


@pytest.mark.parametrize("line", [("SC-1L", "BTL", 10, 4, "3.90"), ("SC-1L", "BTL", 10, 10, "3.50")])
def test_lowered_quantity_or_changed_price_needs_a_credit_note(line):
    conn = fresh()
    send(conn)
    result = send(conn, message_id="M-2", version=2, lines=[line])
    assert (result["state"], result["reason"], result["waits_for"]) == ("waiting", "credit_note", "person")
    assert billed(conn) == 4173


def test_removing_a_billed_line_needs_a_credit_note():
    conn = fresh()
    send(conn)
    result = send(conn, message_id="M-2", version=2, lines=[("PT-ROLL", "RL", 1, 1, "2.10")])
    assert result["reason"] == "credit_note"


def soap(shipped, version):
    return {"order": "SO-9002", "version": version, "customer": "C-104", "lines": [("HS-500", "CS", 10, shipped, "48.00")]}


def test_two_versions_wait_and_only_the_newer_posts_after_approval():
    conn = fresh()
    assert send(conn, **soap(10, 2))["reason"] == "missing_rule"
    assert send(conn, message_id="M-2", **soap(6, 1))["reason"] == "missing_rule"
    engine.approve_rule(conn, 12, "integration developer", "finance controller", "2027-01-04T08:00:00Z")
    assert [r["state"] for r in engine.inbox_rows(conn)] == ["posted", "older"]
    assert billed(conn, "SO-9002") == 48000 and balance(conn, "1300") == -120 * 250
    assert conn.execute("SELECT DISTINCT rule_version FROM journal_line WHERE units IS NOT NULL").fetchone()[0] == 1


def test_rule_approved_by_its_proposer_is_refused():
    conn = fresh()
    with pytest.raises(engine.Refused):
        engine.approve_rule(conn, 12, "integration developer", "integration developer", "2027-01-04T08:00:00Z")
    assert conn.execute("SELECT count(*) FROM unit_rule").fetchone()[0] == 0


def test_rule_approved_twice_at_the_same_moment_one_wins(tmp_path):
    path = str(tmp_path / "night.db")
    first, second = fresh(path), db.open_existing(path)
    engine.approve_rule(first, 12, "integration developer", "finance controller", "2027-01-04T08:00:00Z")
    with pytest.raises(engine.Refused):
        engine.approve_rule(second, 24, "integration developer", "finance controller", "2027-01-04T08:00:00Z")
    assert second.execute("SELECT factor FROM unit_rule").fetchall()[0][0] == 12


def test_tax_is_rounded_once_on_the_whole_order():
    # Each line alone rounds 7% of 0.07 down to 0.00; the whole order, 0.14, gives 0.01.
    conn = fresh()
    send(conn, lines=[("SC-1L", "BTL", 1, 1, "0.07"), ("PT-ROLL", "RL", 1, 1, "0.07")])
    assert balance(conn, "2200") == -1 and billed(conn) == 15


def test_tax_over_two_shipments_holds_the_cent():
    conn = fresh()
    send(conn, version=1, lines=[("SC-1L", "BTL", 2, 1, "0.07")])
    send(conn, message_id="M-2", version=2, lines=[("SC-1L", "BTL", 2, 2, "0.07")])
    assert balance(conn, "2200") == -1


def test_a_broken_file_waits_and_the_next_one_posts():
    conn = fresh()
    assert send(conn, body=b"<SyncSalesOrder><oops>")["reason"] == "broken"
    assert send(conn, message_id="M-2")["state"] == "posted"


@pytest.mark.parametrize(
    "body",
    [
        b'<!DOCTYPE x [<!ENTITY a "aaaa">]>' + xml(),
        xml() + b" " * 200_001,
        xml().replace(b">3.90<", b">3.905<"),
        xml().replace(b'unitCode="BTL">10</ShippedQuantity>', b'unitCode="BTL">1.5</ShippedQuantity>'),
    ],
)
def test_refused_files(body):
    conn = fresh()
    assert send(conn, body=body)["reason"] == "broken"
    assert entries(conn) == 0


def test_header_and_content_disagree():
    conn = fresh()
    d = delivery()
    d["location"] = "SOUTH"
    result = engine.deliver(conn, d)
    assert (result["reason"], result["waits_for"]) == ("header_mismatch", "person")


def test_money_is_stored_as_whole_numbers():
    conn = fresh()
    send(conn)
    rows = conn.execute("SELECT typeof(debit_cents), typeof(credit_cents) FROM journal_line").fetchall()
    assert rows and {tuple(r) for r in rows} == {("integer", "integer")}


@pytest.mark.parametrize("sql", ["UPDATE journal_line SET debit_cents = 1", "DELETE FROM journal_line",
                                 "UPDATE journal_entry SET order_id = 'x'", "DELETE FROM journal_entry"])
def test_the_database_refuses_to_change_what_is_posted(sql):
    conn = fresh()
    send(conn)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(sql)


def test_the_database_refuses_an_entry_whose_sides_differ():
    conn = fresh()
    conn.execute("BEGIN")
    conn.execute("INSERT INTO journal_line (entry_id, account, debit_cents, credit_cents) VALUES (5, '1100', 100, 0)")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO journal_entry (id, tenant, accounting_entity, location, order_id, variation_id,"
                     " inbox_id, posted_at) VALUES (5, 'DEMO', '100', 'NORTH', 'x', 1, 1, 'now')")
    conn.rollback()


def test_a_line_cannot_be_added_to_a_posted_entry():
    conn = fresh()
    send(conn)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO journal_line (entry_id, account, debit_cents, credit_cents) VALUES (1, '1100', 1, 0)")


def test_the_confirm_bod_answers_the_request_bod_id():
    body = night.deliveries()[3]["body"]
    conn = night.post_night(None)
    confirm = conn.execute("SELECT o.body FROM outbox o JOIN inbox i ON i.id = o.inbox_id WHERE i.message_id ="
                           " 'MSG-7328'").fetchone()[0]
    assert b"SO-1007:0?SalesOrder&amp;verb=Sync&amp;variationID=2" in body
    assert "SO-1007:0?SalesOrder&amp;verb=Confirm&amp;variationID=2&amp;sequence=1</BODID>" in confirm
