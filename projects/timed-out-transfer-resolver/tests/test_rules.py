"""The hard rule: a transfer with no answer is never sent again until the provider says what happened."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from resolver import db, payouts, provider


@pytest.fixture(autouse=True)
def fresh():
    provider.set_down(False)
    db.reset()


def row(household):
    with db.connect() as c:
        return c.execute("SELECT * FROM transfers WHERE household = %s", (household,)).fetchone()


def payments(household):
    """What actually left the provider's account, as the provider sees it."""
    phone = row(household)["phone"]
    return [p for p in provider.statement() if p["phone"] == phone]


def age(household):
    with db.connect() as c:
        c.execute("UPDATE transfers SET sent_at = now() - interval '1 hour' WHERE household = %s", (household,))


def test_the_seeded_run_leaves_four_unanswered_and_one_declined():
    with db.connect() as c:
        states = {r["state"]: r["n"] for r in c.execute("SELECT state, count(*) AS n FROM transfers GROUP BY state")}
    assert states == {"paid": 7, "unknown": 4, "declined": 1}


def test_an_unanswered_transfer_cannot_be_sent_again():
    with pytest.raises(payouts.Refused, match="Check with the provider"):
        payouts.send(row("HH-1001")["id"])
    assert len(payments("HH-1001")) == 1


def test_a_paid_transfer_cannot_be_sent_again():
    with pytest.raises(payouts.Refused, match="already"):
        payouts.send(row("HH-1006")["id"])
    assert len(payments("HH-1006")) == 1


def test_checking_closes_what_was_paid_and_releases_what_never_arrived():
    report = payouts.check()
    assert report == {"checked": 4, "was_paid": 2, "never_arrived": 1, "still_open": 1, "declined": 0, "no_reply": 0,
                      "blind_retry_double_households": 3, "blind_retry_double_amount": 45000}
    assert [row(h)["state"] for h in ("HH-1001", "HH-1002", "HH-1003", "HH-1004")] == \
        ["paid", "paid", "ready", "unknown"]


def test_resending_a_lost_transfer_keeps_the_reference_and_pays_once():
    reference = row("HH-1003")["reference"]
    payouts.check()
    payouts.send(row("HH-1003")["id"])
    assert row("HH-1003")["state"] == "paid" and row("HH-1003")["reference"] == reference
    assert len(payments("HH-1003")) == 1


def test_a_payment_that_turns_up_late_is_found_before_resending():
    payouts.check()
    t = row("HH-1003")
    provider.send(t["reference"], t["phone"], t["amount"])
    with pytest.raises(payouts.Refused, match="already paid"):
        payouts.send(t["id"])
    assert row("HH-1003")["state"] == "paid" and len(payments("HH-1003")) == 1


def test_when_the_status_service_is_down_nothing_changes():
    provider.set_down(True)
    with pytest.raises(payouts.NoAnswer):
        payouts.check()
    assert row("HH-1003")["state"] == "unknown"
    provider.set_down(False)
    assert payouts.check()["never_arrived"] == 1


def test_no_record_is_not_trusted_straight_after_sending():
    with db.connect() as c:
        c.execute("UPDATE transfers SET sent_at = now() WHERE household = 'HH-1003'")
    assert payouts.check()["never_arrived"] == 0
    assert row("HH-1003")["state"] == "unknown"


def test_a_crash_between_sending_and_recording_is_recovered_without_paying_twice():
    payouts.check()
    t = row("HH-1003")

    def die(*_):
        provider.send(t["reference"], t["phone"], t["amount"])
        raise SystemExit("process killed")

    with pytest.raises(SystemExit):
        payouts.send(t["id"], deliver=die)
    assert row("HH-1003")["state"] == "sending"
    with pytest.raises(payouts.Refused):
        payouts.send(t["id"])
    age("HH-1003")
    payouts.check()
    assert row("HH-1003")["state"] == "paid" and len(payments("HH-1003")) == 1


def test_two_clicks_at_once_pay_once():
    payouts.check()
    tid = row("HH-1003")["id"]

    def click(_):
        try:
            payouts.send(tid)
            return "sent"
        except payouts.Refused:
            return "refused"

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(click, range(8)))
    assert results.count("sent") == 1 and len(payments("HH-1003")) == 1


def test_a_declined_transfer_needs_a_corrected_number_and_gets_a_new_reference():
    t = row("HH-1005")
    with pytest.raises(payouts.Refused, match="number"):
        payouts.send(t["id"])
    with pytest.raises(payouts.Refused, match="HH-1006"):
        payouts.correct_number(t["id"], row("HH-1006")["phone"])
    payouts.correct_number(t["id"], "+000 555 0199")
    after = row("HH-1005")
    assert after["state"] == "paid" and after["reference"] != t["reference"]
    assert len(payments("HH-1005")) == 1


def test_an_unanswered_number_cannot_be_changed():
    with pytest.raises(payouts.Refused):
        payouts.correct_number(row("HH-1001")["id"], "+000 555 0199")


def test_the_statement_closes_open_transfers_and_proves_nobody_was_paid_twice():
    payouts.check()
    payouts.send(row("HH-1003")["id"])
    report = payouts.match()
    assert report == {"provider_payments": 11, "paid_here": 11, "closed_now": 1, "paid_twice": [], "problems": []}
    assert row("HH-1004")["state"] == "paid"


def test_the_statement_exposes_a_double_payment():
    t = row("HH-1006")
    provider.send(t["reference"], t["phone"], t["amount"])
    assert payouts.match()["paid_twice"] == ["HH-1006"]


def test_the_statement_flags_money_we_cannot_explain():
    provider.send("NOT-OURS", "+000 555 0101", 15000)
    assert any("NOT-OURS" in p for p in payouts.match()["problems"])


def pay_late(reference):
    """The provider declined it, then paid it after all."""
    with db.connect() as c:
        c.execute("UPDATE provider.payments SET status = 'completed' WHERE reference = %s", (reference,))


def test_a_declined_request_that_was_paid_after_all_blocks_the_new_number():
    pay_late("FR1-1005-A")
    with pytest.raises(payouts.Refused, match="already paid"):
        payouts.correct_number(row("HH-1005")["id"], "+000 555 0199")
    assert row("HH-1005")["state"] == "paid" and row("HH-1005")["reference"] == "FR1-1005-A"
    assert len(payments("HH-1005")) == 1


def test_the_number_is_not_changed_while_the_status_service_is_down():
    provider.set_down(True)
    with pytest.raises(payouts.NoAnswer, match="nothing changed"):
        payouts.correct_number(row("HH-1005")["id"], "+000 555 0199")
    assert row("HH-1005")["state"] == "declined" and row("HH-1005")["reference"] == "FR1-1005-A"


def test_the_statement_finds_a_household_paid_under_an_old_and_a_new_reference():
    payouts.correct_number(row("HH-1005")["id"], "+000 555 0199")
    pay_late("FR1-1005-A")
    report = payouts.match()
    assert report["paid_twice"] == ["HH-1005"]
    assert report["problems"] == ["FR1-1005-A was paid after the provider had declined it."]


def test_a_reference_stays_readable_after_many_corrections():
    tid = row("HH-1005")["id"]
    with db.connect() as c:
        c.execute("UPDATE transfers SET revision = 26, reference = 'FR1-1005-Z' WHERE id = %s", (tid,))
    payouts.correct_number(tid, "+000 555 0199")
    assert row("HH-1005")["reference"] == "FR1-1005-R27"


def test_sending_all_four_again_blind_really_pays_three_households_twice():
    stuck = [row(h) for h in ("HH-1001", "HH-1002", "HH-1003", "HH-1004")]
    for t in stuck:
        provider.send(t["reference"], t["phone"], t["amount"])
        provider.status(t["reference"])
    assert [len(payments(t["household"])) for t in stuck] == [2, 2, 1, 2]
