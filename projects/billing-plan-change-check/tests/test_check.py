from datetime import date

import pytest

from plancheck.book import read_book
from plancheck.check import Fault, HouseRules, broken, harm, review
from plancheck.engine import run
from plancheck.plan import InputError
from test_engine import plan

LEAD = "invoice/@leadDays"
INC, RECALC = "adjustment/@increase", "adjustment/@recalculate"
BOOK = read_book(
    """account,effective,premium,pays,endorsements
GROWS,2026-01-15,1200.00,due date,2026-03-10 180.00
SLOW,2026-01-15,1200.00,invoice+22,
QUIET,2026-01-15,1200.00,due date,
STOPS,2026-01-15,1200.00,stops after 2,
"""
)
NOW = plan(increase="nextInvoice")


def rows(result):
    return {a["account"]: a for a in result["accounts"]}


def test_a_big_increase_on_one_invoice_is_a_jump():
    # 106.66, then 286.66: 2.69 times as much.
    found = broken(BOOK[0], run(BOOK[0], NOW), HouseRules())
    assert list(found) == ["jump"]
    assert "$106.66" in found["jump"].text and "$286.66" in found["jump"].text
    assert broken(BOOK[0], run(BOOK[0], NOW), HouseRules(jump=3.0)) == {}


def test_a_customer_who_stopped_paying_gets_a_notice_and_no_rule_is_broken():
    got = run(BOOK[3], NOW)
    assert got.cancelled and broken(BOOK[3], got, HouseRules()) == {}


def test_the_rules_for_days_name_the_days():
    found = broken(BOOK[3], run(BOOK[3], plan(leadDays="14", noticeDays="7")), HouseRules())
    assert "14 days" in found["pay_days"].text and "7 days" in found["short_notice"].text


def test_one_change_is_blamed_alone_and_a_pair_only_when_neither_does_it_alone():
    new = plan(increase="spread", recalculate="all", leadDays="15", remainder="first")
    got = rows(review(NOW, new, BOOK, HouseRules()))
    assert {b["rule"]: b["because"] for b in got["SLOW"]["breaks"]} == {"false_notice": [LEAD]}
    # Spreading alone is fine, "all" alone never runs for an increase on the next invoice: it takes both.
    assert {b["rule"]: b["because"] for b in got["GROWS"]["breaks"]} == {
        r: [INC, RECALC] for r in ("sent", "false_notice", "cancelled")
    }
    assert [r["rule"] for r in got["GROWS"]["repairs"]] == ["jump"]
    assert got["QUIET"]["breaks"] == [] and got["QUIET"]["result"] == "changed"  # sent ten days later
    assert got["STOPS"]["breaks"] == []


def test_six_cents_on_another_invoice_is_only_cents():
    got = review(NOW, plan(increase="nextInvoice", remainder="first"), BOOK, HouseRules())
    assert got["counts"] == {
        "policies": 4,
        "breaks": 0,
        "repairs": 0,
        "already": 1,
        "worse": 0,
        "same": 0,
        "cents": 4,
        "changed": 0,
    }


def test_the_safe_part_keeps_what_repairs_and_takes_out_as_little_as_it_can():
    new = plan(increase="spread", recalculate="all", leadDays="15", remainder="first")
    got = review(NOW, new, BOOK, HouseRules())
    assert not got["may_go"]
    assert got["take_out"] == [LEAD, RECALC]
    after = review(NOW, plan(increase="spread", remainder="first"), BOOK, HouseRules())
    assert after["may_go"] and after["take_out"] == [] and after["counts"]["repairs"] == 1


def test_another_value_can_be_as_good_as_taking_it_out():
    assert review(NOW, plan(increase="nextInvoice", leadDays="20"), BOOK, HouseRules())["may_go"]


def test_what_is_wrong_today_is_reported_but_does_not_stop_the_change():
    book = read_book("account,effective,premium,pays,endorsements\nLATE,2026-01-15,1200.00,invoice+40,\n")
    got = review(NOW, plan(increase="nextInvoice", remainder="first"), book, HouseRules())
    assert got["may_go"] and got["accounts"][0]["already"][0]["rule"] == "false_notice"


def test_no_change_and_too_many_changes():
    same = review(NOW, NOW, BOOK, HouseRules())
    assert same["may_go"] and same["changes"] == []
    many = plan(
        percent="25", count="8", firstDueAfterDays="31", remainder="first", leadDays="20", minimum="5.00", installmentFee="4.00"
    )
    with pytest.raises(InputError, match="8 settings"):
        review(NOW, many, BOOK, HouseRules())


def test_the_two_schedules_are_lined_up_by_invoice_number():
    from plancheck.check import compare

    got = compare(BOOK[1], NOW, plan(increase="nextInvoice", leadDays="15"))
    one = got["invoices"][1]
    assert one["now"]["sent"] == date(2026, 1, 20) and one["new"]["sent"] == date(2026, 1, 30)
    assert one["now"]["notice"] is None and one["new"]["notice"] == date(2026, 2, 19)
    assert set(one["differs"]) == {"sent", "paid_on", "notice"}


def test_a_late_payer_who_only_got_a_notice_and_is_now_cancelled_is_a_new_fault():
    # 37 days after the invoice: 12 days late with 25 lead days, the cancellation comes 15 days after the due date.
    # With 15 lead days the money comes 22 days late.
    book = read_book("account,effective,premium,pays,endorsements\nLATE,2026-01-15,1200.00,invoice+37,\n")
    got = review(NOW, plan(increase="nextInvoice", leadDays="15"), book, HouseRules())
    assert [b["rule"] for b in got["accounts"][0]["breaks"]] == ["cancelled"]
    # On time enough again when 37 - lead <= 15.
    assert got["changes"][0]["nearest"] == "22"


def test_a_fault_of_today_that_gets_worse_stops_the_change():
    # 14 days to pay is one too few today. 3 days are twelve too few.
    now, new = plan(increase="nextInvoice", leadDays="14"), plan(increase="nextInvoice", leadDays="3")
    got = review(now, new, BOOK, HouseRules())
    quiet = rows(got)["QUIET"]
    assert not got["may_go"] and got["take_out"] == [LEAD] and got["counts"]["worse"] == 4
    assert [(b["rule"], b["because"]) for b in quiet["breaks"]] == [("pay_days", [LEAD])]
    assert "3 days" in quiet["breaks"][0]["text"] and "14 days" in quiet["breaks"][0]["today"]
    assert quiet["already"] == []
    # The other way round it gets better, but is still wrong: that does not stop it.
    better = review(new, now, BOOK, HouseRules())
    assert better["may_go"] and rows(better)["QUIET"]["already"][0]["rule"] == "pay_days"


def test_the_same_number_of_wrong_notices_is_not_worse():
    # 32 days after the invoice is 7 days late with 25 lead days, on each of the nine installments.
    # With 6 grace days instead of 5 there are still nine.
    book = read_book("account,effective,premium,pays,endorsements\nLATE,2026-01-15,1200.00,invoice+32,\n")
    got = review(NOW, plan(increase="nextInvoice", graceDays="6"), book, HouseRules())
    assert got["may_go"] and "9 such notices" in got["accounts"][0]["already"][0]["text"]


def test_a_shift_of_a_few_cents_does_not_make_an_old_fault_worse():
    def got(rule, now, new):
        return harm({rule: Fault("", now)}, {rule: Fault("", new)})

    assert (got("sent", 500, 600), got("sent", 500, 601)) == ([], ["sent"])
    assert (got("jump", 2.5, 2.54), got("jump", 2.5, 2.56)) == ([], ["jump"])
    assert got("pay_days", 1, 2) == ["pay_days"]
