"""Every expected amount and date here was worked out on paper first."""

from datetime import date

import pytest

from plancheck.book import read_book
from plancheck.engine import run, schedule
from plancheck.plan import read_plan

HEAD = "account,effective,premium,pays,endorsements\n"


def plan(**change):
    values = {
        "percent": "20",
        "count": "9",
        "firstDueAfterDays": "30",
        "remainder": "last",
        "leadDays": "25",
        "minimum": "0.00",
        "installmentFee": "0.00",
        "increase": "spread",
        "decrease": "spread",
        "recalculate": "unbilled",
        "tolerance": "1.00",
        "graceDays": "5",
        "noticeDays": "10",
    } | change
    return read_plan(
        """<billingPlan><downPayment percent="{percent}"/>
        <installments count="{count}" firstDueAfterDays="{firstDueAfterDays}" remainder="{remainder}"/>
        <invoice leadDays="{leadDays}" minimum="{minimum}" installmentFee="{installmentFee}"/>
        <adjustment increase="{increase}" decrease="{decrease}" recalculate="{recalculate}"/>
        <nonPay tolerance="{tolerance}" graceDays="{graceDays}" noticeDays="{noticeDays}"/></billingPlan>""".format(**values),
        "Test",
    )


def policy(pays="due date", endorsements="", premium="1200.00", effective="2026-01-15"):
    return read_book(f"{HEAD}A,{effective},{premium},{pays},{endorsements}")[0]


def amounts(outcome):
    return [i.amount for i in outcome.installments]


def test_the_schedule_adds_up_and_the_cents_go_where_the_plan_says():
    # 20% of 1200.00 is 240.00. 960.00 / 9 = 106.66 with 6 cents left over.
    last = schedule(120000, date(2026, 1, 15), plan())
    assert [i.amount for i in last] == [24000] + [10666] * 8 + [10672]
    first = schedule(120000, date(2026, 1, 15), plan(remainder="first"))
    assert [i.amount for i in first] == [24000, 10672] + [10666] * 8
    assert [i.due for i in last][:4] == [date(2026, 1, 15), date(2026, 2, 14), date(2026, 3, 14), date(2026, 4, 14)]


def test_a_due_day_of_31_uses_the_last_day_of_a_short_month():
    # 30 days after December 1 is December 31.
    due = [i.due for i in schedule(120000, date(2025, 12, 1), plan())]
    assert due[1:5] == [date(2025, 12, 31), date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31)]


def test_an_increase_is_spread_over_what_was_not_sent_yet():
    # March 10: number 2 (due March 14) went out February 17. Numbers 3 to 9 share 180.00: 25.71 each, 3 cents left.
    got = run(policy(endorsements="2026-03-10 180.00"), plan())
    assert amounts(got) == [24000, 10666, 10666] + [10666 + 2571] * 6 + [10672 + 2571 + 3]
    assert sum(amounts(got)) == 138000 == got.owed
    assert not any(i.notice for i in got.installments)


def test_an_increase_on_the_next_invoice_lands_there_in_full():
    got = run(policy(endorsements="2026-03-10 180.00"), plan(increase="nextInvoice"))
    assert amounts(got)[2:5] == [10666, 28666, 10666]


def test_recalculating_a_sent_invoice_sends_a_paying_customer_a_cancellation_notice():
    # 180.00 over numbers 2 to 9 is 22.50 each. The customer pays the 106.66 printed on number 2. 22.50 stays open.
    got = run(policy(endorsements="2026-03-10 180.00"), plan(recalculate="all"))
    two = got.installments[2]
    assert (two.billed, two.amount, two.paid, two.changed_after_sent) == (10666, 12916, 10666, 2250)
    assert (two.notice, two.cancels) == (date(2026, 3, 19), date(2026, 3, 29))
    assert got.cancelled == date(2026, 3, 29)


def test_a_decrease_never_makes_an_installment_negative_and_the_rest_is_refunded():
    # December 1: only number 9 (due October 14 at the latest) is long sent, so nothing is left to reduce.
    late = run(policy(endorsements="2026-12-01 -50.00"), plan())
    assert late.refunded == 5000
    # September 10: number 8 (due September 14) is sent. Number 9 is the only one left: 106.72. The other 93.28 go back.
    got = run(policy(endorsements="2026-09-10 -200.00"), plan())
    assert (amounts(got)[-1], got.refunded) == (0, 9328)
    assert sum(amounts(got)) - got.refunded == got.owed == 100000


def test_an_increase_after_the_last_invoice_gets_an_invoice_of_its_own():
    got = run(policy(endorsements="2026-11-02 73.00"), plan())
    extra = got.installments[-1]
    assert (extra.number, extra.amount, extra.sent, extra.due) == (10, 7300, date(2026, 11, 2), date(2026, 11, 27))


@pytest.mark.parametrize(
    ("days", "lead", "notice"),
    [
        (22, "25", None),  # paid 3 days before the due date
        (22, "15", date(2026, 2, 19)),  # paid February 21, 7 days late; the notice goes out after 5
        (18, "15", None),  # 3 days late, inside the grace days
    ],
)
def test_the_same_habit_is_on_time_or_late_depending_on_the_lead_days(days, lead, notice):
    got = run(policy(pays=f"invoice+{days}"), plan(leadDays=lead))
    assert got.installments[1].notice == notice
    assert got.cancelled is None  # the money comes before the cancellation date


def test_a_customer_who_stops_paying_is_cancelled_and_billed_no_further():
    got = run(policy(pays="stops after 2"), plan())
    # Number 3 is due April 14, the notice goes out April 19, the policy ends April 29. Number 4 went out April 19, too.
    assert got.cancelled == date(2026, 4, 29)
    assert [i.number for i in got.installments if i.sent] == [0, 1, 2, 3, 4]


def test_a_short_payment_inside_the_tolerance_is_let_go():
    assert run(policy(pays="invoice+10 short 3.00"), plan()).installments[1].notice == date(2026, 2, 19)
    assert run(policy(pays="invoice+10 short 3.00"), plan(tolerance="5.00")).cancelled is None


def test_a_small_invoice_waits_for_the_next_one():
    # 100.00: 20.00 down, 8.88 each, 8.96 at the end. Under 10.00 each rolls on: 17.76, 17.76, 17.76, 17.76, 8.96.
    got = run(policy(premium="100.00"), plan(minimum="10.00"))
    assert [i.billed for i in got.installments if i.sent] == [2000, 1776, 1776, 1776, 1776, 896]
    assert sum(amounts(got)) == 10000


def test_the_fee_is_on_each_installment_invoice_but_not_on_the_down_payment():
    got = run(policy(), plan(installmentFee="4.00"))
    assert [i.billed for i in got.installments][:2] == [24000, 11066]


def test_an_increase_does_not_land_on_an_invoice_whose_day_has_passed():
    # The decrease of 110.00 empties number 3 (due April 14), so it is never sent. On June 10 numbers 1 to 5 are done.
    # The increase goes on number 6 (due July 14), not on number 3 with a due date in the past.
    got = run(
        policy(endorsements="2026-03-10 -110.00; 2026-06-10 90.00"),
        plan(increase="nextInvoice", decrease="nextInvoice"),
    )
    assert amounts(got)[3:8] == [0, 10666 + 10666 - 11000, 10666, 10666 + 9000, 10666]
    assert got.installments[3].sent is None
    assert not any(i.notice for i in got.installments)


def test_a_policy_is_not_cancelled_after_its_term_has_ended():
    # Number 11 is due December 14. Notice on December 19 plus 60 days is February 17, the term ends January 15.
    got = run(policy(pays="stops after 10"), plan(count="11", noticeDays="60"))
    assert got.installments[11].notice == date(2026, 12, 19)
    assert got.cancelled is None
