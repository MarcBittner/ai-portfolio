"""Found by the first run of the test month ends, repaired afterwards."""

from decimal import Decimal as D

from helpers import hold, money, run, split, trade


def test_a_delivery_belongs_to_the_trade_made_one_business_day_before():
    (d,) = run([trade("AAA", -25, "10.00", "2026-12-31"), hold("AAA", 75, "10.00")],
               [trade("AAA", -25, "10.00", "2026-12-30"), trade("AAA", -25, "10.00", "2026-12-31"),
                hold("AAA", 50, "10.00")]).differences
    assert d.status == "explained" and d.candidates[0].causes == ("trade_not_settled",)


def test_the_same_reference_a_day_later_is_the_same_thing_again():
    paid = money("-500.00", "P1", "2026-12-10")
    (d,) = run([paid], [paid, money("-500.00", "P1", "2026-12-11")]).differences
    assert d.status == "explained" and d.candidates[0].causes == ("booked_twice",)


def test_split_missing_and_old_price_together_value_the_new_shares_once():
    result = run([split("AAA", 1000), hold("AAA", 2000, "10.00")], [hold("AAA", 1000, "21.00", "2026-12-14")])
    assert len(result.differences) == 2
    total = sum(d.candidates[0].effect for d in result.differences)
    assert total == D("-0.01")  # 2,000 x 10.00 is 1,000 less than 1,000 x 21.00, over 100,000 shares
