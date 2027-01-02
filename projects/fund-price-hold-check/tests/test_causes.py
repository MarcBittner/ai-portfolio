"""Each of the seven entries balances, and its effect on the price of one share matches a figure worked out by hand."""

from decimal import Decimal as D

from helpers import aside, div, hold, money, run, split, trade


def only(result):
    (difference,) = result.differences
    return difference


def candidate(difference, *causes):
    return next(c for c in difference.candidates if c.causes == causes)


def balanced(entry):
    return sum(line.debit for line in entry) == sum(line.credit for line in entry)


def test_trade_not_settled_changes_nothing():
    d = only(run([hold("AAA", 100, "10.00")], [trade("AAA", 50, "10.00", "2026-12-31"), hold("AAA", 150, "10.00")]))
    assert d.status == "explained"
    assert d.candidates[0].causes == ("trade_not_settled",)
    assert d.candidates[0].entry == () and d.candidates[0].effect == 0


def test_dividend_not_paid_changes_nothing():
    d = only(run([], [div("AAA", "500.00", "2026-12-29", "2027-01-08")]))
    assert (d.status, d.candidates[0].causes, d.candidates[0].effect) == ("explained", ("dividend_not_paid",), 0)


def test_set_aside_payment_and_unexpected_cost_both_add_up():
    d = only(run([money("-2500.00")], [aside("2500.00")]))
    assert d.status == "asked"
    paid, new = candidate(d, "set_aside_payment"), candidate(d, "cost_not_set_aside")
    assert balanced(paid.entry) and balanced(new.entry)
    assert paid.effect == 0
    assert new.effect == D("-0.025")  # 2,500 over 100,000 shares
    assert d.candidates[0] is paid


def test_booked_twice_trade_moves_the_price_only_by_the_gain():
    buy = trade("AAA", 100, "10.00", "2026-12-04", "T1")
    d = only(run([trade("AAA", 100, "10.00", "2026-12-07", "T1"), hold("AAA", 100, "12.00")],
                 [buy, buy, hold("AAA", 200, "12.00")]))
    (c,) = d.candidates
    assert c.causes == ("booked_twice",) and balanced(c.entry)
    assert c.effect == D("-0.002")  # 100 shares x (12 - 10) = 200, over 100,000 shares


def test_booked_twice_cost_gives_the_money_back():
    fee = money("-300.00", "F1")
    d = only(run([fee], [fee, fee]))
    (c,) = d.candidates
    assert c.causes == ("booked_twice",) and balanced(c.entry) and c.effect == D("0.003")


def test_bank_booked_twice_leaves_the_price():
    fee = money("-300.00", "F1")
    d = only(run([fee, fee], [fee]))
    (c,) = d.candidates
    assert c.causes == ("booked_twice",) and c.entry == () and c.effect == 0 and c.bank_wrong


def test_split_missing_in_the_books_moves_the_price_a_lot():
    d = only(run([split("AAA", 1000), hold("AAA", 2000, "20.00")], [hold("AAA", 1000, "20.00")]))
    (c,) = d.candidates
    assert c.causes == ("split_one_side",) and balanced(c.entry) and c.effect == D("0.2")


def test_split_missing_at_the_bank_leaves_the_price():
    d = only(run([hold("AAA", 1000, "20.00")], [split("AAA", 1000), hold("AAA", 2000, "20.00")]))
    assert d.candidates[0].effect == 0 and d.candidates[0].bank_wrong


def test_old_price_in_the_books():
    d = only(run([hold("AAA", 1000, "19.50")], [hold("AAA", 1000, "20.00", "2026-12-30")]))
    (c,) = d.candidates
    assert c.causes == ("old_price",) and balanced(c.entry) and c.effect == D("-0.005")


def test_old_price_at_the_bank_leaves_the_price():
    d = only(run([hold("AAA", 1000, "19.50", "2026-12-30")], [hold("AAA", 1000, "20.00")]))
    assert d.candidates[0].effect == 0 and d.candidates[0].bank_wrong
