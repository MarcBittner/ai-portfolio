from datetime import date

import pytest

from cycle_desk.ledger.billing import Segment, compute_bill, period_bounds

START, END = period_bounds("2026-11")
FIX = Segment("FIX12", "Fixed", 119, 995, date(2026, 10, 1))
FLEX = Segment("FLEX", "Flex", 142, 0, date(2026, 10, 1))


def reads(wh, skip=()):
    return {date(2026, 11, d): wh for d in range(1, 31) if d not in skip}


def test_single_plan_energy_and_base_fee():
    bill = compute_bill([FIX], reads(20000), START, END)
    assert [(ln.kind, ln.amount_cents) for ln in bill.lines] == [("energy", 7140), ("base_fee", 995)]
    assert bill.estimated_days == []


def test_mid_cycle_switch_splits_energy_and_prorates_base_fee():
    switch = Segment("FIX12", "Fixed", 119, 995, date(2026, 11, 16))
    bill = compute_bill([FLEX, switch], reads(20000), START, END)
    kinds = [(ln.kind, ln.plan_code, ln.amount_cents) for ln in bill.lines]
    assert kinds == [("energy", "FLEX", 4260), ("energy", "FIX12", 3570), ("base_fee", "FIX12", 498)]


def test_missing_reads_are_estimated_and_flagged():
    bill = compute_bill([FIX], reads(20000, skip=(10, 11, 12)), START, END)
    assert bill.estimated_days == [date(2026, 11, d) for d in (10, 11, 12)]
    assert bill.lines[0].amount_cents == 7140


def test_rounding_is_half_up():
    seg = Segment("X", "X", 5, 0, date(2026, 10, 1))
    one_day = {date(2026, 11, d): 0 for d in range(1, 31)}
    one_day[date(2026, 11, 1)] = 100
    assert compute_bill([seg], one_day, START, END).lines[0].amount_cents == 0
    one_day[date(2026, 11, 1)] = 1000
    assert compute_bill([seg], one_day, START, END).lines[0].amount_cents == 1


def test_no_reads_or_no_plan_is_an_error():
    with pytest.raises(ValueError):
        compute_bill([FIX], {}, START, END)
    with pytest.raises(ValueError):
        compute_bill([Segment("X", "X", 1, 0, date(2026, 11, 5))], reads(1000), START, END)
