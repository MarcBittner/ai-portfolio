from datetime import date
from decimal import Decimal as D
from itertools import product

from mondaysetup.billing import Terms, contract_total, end_of_term, line_items, schedule


def terms(**kw):
    base = dict(start=date(2027, 1, 1), end=date(2027, 12, 31), fee=D("1200"), invoice_day=1)
    return Terms(**{**base, **kw})


def amounts(t, usage=None):
    return [i.amount for i in schedule(t, usage)]


def test_middle_of_month_is_charged_by_share_of_days():
    rows = schedule(terms(start=date(2027, 4, 16), end=date(2028, 3, 31), fee=D("2200")))
    assert (rows[0].date, rows[0].amount, len(rows)) == (date(2027, 4, 16), D("1100.00"), 12)
    assert rows[1].date == date(2027, 5, 1)


def test_setup_fee_in_two_halves_keeps_the_odd_cent():
    rows = amounts(terms(fee=D("1800"), setup=D("1250.25"), setup_second=3))
    assert rows[0] == D("2425.13") and rows[1] == D("1800.00") and rows[2] == D("2425.12")


def test_rise_waits_for_july_even_when_the_year_is_over_in_may():
    rows = amounts(terms(fee=D("3000"), rise=(D("3"), date(2026, 5, 15), "07-01")))
    assert rows[5] == D("3000.00") and rows[6] == D("3090.00")


def test_rise_after_july_follows_the_anniversary():
    rows = amounts(terms(fee=D("1000"), rise=(D("3"), date(2026, 9, 10), "07-01")))
    assert rows[8] == D("1000.00") and rows[9] == D("1030.00")


def test_hours_above_the_limit_are_billed_a_month_later():
    rows = schedule(terms(hours=(20, D("95"))), usage={"2027-02": D("23")})
    assert rows[1].amount == D("1200.00") and rows[2].amount == D("1485.00")
    assert rows[2].lines[-1].label == "3 extra hours worked in February 2027"


def test_discount_is_for_the_first_three_invoices_only():
    rows = amounts(terms(start=date(2027, 3, 15), end=date(2028, 2, 29), fee=D("3100"), discount=(D("10"), 3)))
    assert rows[:4] == [D("1530.00"), D("2790.00"), D("2790.00"), D("3100.00")]
    assert sum(rows) == D("35010.00")


def test_term_ending_on_the_last_day_of_february_knows_the_leap_year():
    assert end_of_term(date(2027, 3, 15), {"kind": "last_day_of_month", "month": "2028-02"}) == date(2028, 2, 29)
    assert end_of_term(date(2027, 3, 15), {"kind": "last_day_of_month", "month": "2027-02"}) == date(2027, 2, 28)
    assert end_of_term(date(2027, 3, 1), {"kind": "calendar_months", "months": 12}) == date(2028, 2, 29)


def test_invoices_and_line_items_add_up_to_the_total_to_the_cent():
    starts = [date(2027, 1, 1), date(2027, 2, 14), date(2027, 5, 31)]
    fees = [D("1000"), D("1234.57"), D("999.99")]
    setups = [(None, None), (D("333.33"), None), (D("1250.25"), 2)]
    discounts = [None, (D("10"), 3), (D("7.5"), 3)]
    rises = [None, (D("3"), date(2026, 5, 15), "07-01")]
    for s, fee, (setup, second), discount, rise in product(starts, fees, setups, discounts, rises):
        t = terms(start=s, end=date(2028, 2, 29), fee=fee, setup=setup, setup_second=second,
                  discount=discount, rise=rise)
        rows = schedule(t)
        total = contract_total(t)
        assert sum(r.amount for r in rows) == total
        assert sum(i.price * i.months for i in line_items(t)) == total


def test_a_split_setup_fee_does_not_split_the_monthly_line_item():
    items = line_items(terms(setup=D("1500"), setup_second=2))
    assert [(i.recurring, i.months) for i in items] == [(True, 12), (False, 1), (False, 1)]
