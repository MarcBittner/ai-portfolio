from datetime import date, timedelta

import pytest

from claimtrace.rules import RULES, decide

KEYS = date(2026, 9, 1)  # a Tuesday; day 21 is a Tuesday too


def deposit(day=10, deductions="100.00", receipts="yes", paid="1850.00", back="400.00", keys=KEYS):
    return {
        "deposit_paid": paid,
        "refunded": back,
        "keys_returned": keys.isoformat(),
        "list_sent": (keys + timedelta(days=day)).isoformat(),
        "cleaning_repairs": deductions,
        "receipts_attached": receipts,
    }


def test_day_21_is_on_time_and_day_22_is_late():
    on_time = decide("deposit", deposit(day=21))
    late = decide("deposit", deposit(day=22))
    assert (on_time.status, on_time.amount) == ("nothing", 0)
    assert (late.status, late.amount) == ("owed", 145_000)
    assert late.days == 22 and late.limit == 21


def test_late_list_owes_the_deposit_less_what_came_back():
    claim = decide("deposit", deposit(day=34, deductions="1450.00", receipts="no"))
    assert claim.headline == "Likely owed: $1,450.00"
    assert "day 34" in claim.reason and "21" in claim.reason


@pytest.mark.parametrize("amount,status", [("125.00", "nothing"), ("125.01", "disputed")])
def test_receipts_are_needed_above_125(amount, status):
    claim = decide("deposit", deposit(deductions=amount, receipts="no"))
    assert claim.status == status
    assert claim.disputed == (12_501 if status == "disputed" else 0)


def test_weekend_days_count_and_a_weekend_deadline_goes_to_a_person():
    friday = date(2026, 9, 4)
    assert decide("deposit", deposit(day=21, keys=friday)).status == "nothing"
    saturday = date(2026, 9, 5)  # day 21 is Saturday, 26 September
    assert decide("deposit", deposit(day=23, keys=saturday)).status == "check"
    assert decide("deposit", deposit(day=24, keys=saturday)).status == "owed"


def test_an_open_fact_blocks_only_if_the_answer_needs_it():
    facts = deposit(day=34) | {"cleaning_repairs": None, "receipts_attached": None}
    assert decide("deposit", facts).status == "owed"
    on_time = deposit(day=10) | {"cleaning_repairs": None}
    assert decide("deposit", on_time).needs == ["cleaning_repairs"]
    assert decide("deposit", deposit() | {"keys_returned": None}).status == "check"


def test_dates_in_the_wrong_order_go_to_a_person():
    assert decide("deposit", deposit(day=-3)).status == "check"


def card(day, first="86.40", second="86.40", twice="yes"):
    sent = date(2026, 6, 5)
    return {
        "statement_sent": sent.isoformat(),
        "notice_received": (sent + timedelta(days=day)).isoformat(),
        "charge_first": first,
        "charge_second": second,
        "same_purchase": twice,
    }


@pytest.mark.parametrize("day,status,amount", [(60, "owed", 8640), (61, "too_late", 0)])
def test_the_card_notice_must_arrive_within_60_days(day, status, amount):
    claim = decide("card", card(day))
    assert (claim.status, claim.amount) == (status, amount)


def test_two_different_charges_are_not_a_double_charge():
    assert decide("card", card(20, twice="no")).status == "nothing"


def test_every_rule_names_its_public_source():
    for rule in RULES.values():
        assert rule.url.startswith("https://") and rule.source and rule.text
