"""Business days are counted with the credit union's own closed days."""
from datetime import date

from dispute_form import dates


def test_ten_business_days_skip_weekends_and_new_years_day():
    assert dates.business_days_after(date(2026, 12, 31), 10) == date(2027, 1, 15)


def test_the_next_holiday_is_skipped_too():
    assert dates.business_days_after(date(2027, 1, 15), 1) == date(2027, 1, 19)


def test_a_message_on_a_saturday_starts_counting_on_monday():
    assert dates.business_days_after(date(2027, 1, 2), 1) == date(2027, 1, 4)


def test_new_account_gets_twenty_business_days_and_ninety_days():
    d = dates.deadlines(date(2026, 12, 31), first_deposit=date(2026, 12, 8), charged=date(2026, 12, 29),
                        channel="card", in_state=True)
    assert (d["due"], d["final"]) == (date(2027, 2, 1), date(2027, 3, 31))


def test_ninety_days_for_a_card_purchase_and_out_of_state_but_45_for_a_cash_machine():
    base = dict(received=date(2026, 12, 31), first_deposit=date(2019, 4, 2), charged=date(2026, 12, 29))
    assert dates.deadlines(channel="card", in_state=True, **base)["final"] == date(2027, 3, 31)
    assert dates.deadlines(channel="atm", in_state=True, **base)["final"] == date(2027, 2, 14)
    assert dates.deadlines(channel="atm", in_state=False, **base)["final"] == date(2027, 3, 31)


def test_later_than_60_days_after_the_statement():
    assert not dates.late(date(2026, 12, 31), date(2026, 11, 1))
    assert dates.late(date(2026, 12, 31), date(2026, 10, 31))
