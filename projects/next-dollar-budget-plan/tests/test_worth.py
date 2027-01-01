from datetime import datetime

from helpers import shop

from nextdollar import worth


def curve(con, months=6):
    return worth.curves(con, last_month="2026-12-01", months=months)


def test_margin_is_price_less_costs_and_refunds_whenever_refunded():
    con = shop([{"totalRefundedSet": 10.0}], refunds=[("#1", datetime(2027, 1, 5), 10.0)])
    assert curve(con)[("A", "video")] == [49.0]


def test_cancelled_test_and_marketplace_orders_do_not_count():
    con = shop([
        {"name": "#1"},
        {"name": "#2", "cancelledAt": datetime(2026, 12, 3)},
        {"name": "#3", "test": True},
        {"name": "#4", "salesChannel": "marketplace", "customer": None},
    ])
    assert curve(con)[("A", "video")] == [59.0]


def test_a_young_group_is_left_out_of_later_months_not_counted_as_zero():
    con = shop([
        {"name": "#1", "createdAt": datetime(2026, 11, 2), "customer": "old"},
        {"name": "#2", "createdAt": datetime(2026, 12, 2), "customer": "old"},
        {"name": "#3", "createdAt": datetime(2026, 12, 3), "customer": "young"},
    ])
    # Month 1: both groups, 59 each. Month 2: only the November group has one.
    assert curve(con)[("A", "video")] == [59.0, 118.0]


def test_a_second_brand_stays_with_the_row_that_won_the_customer():
    con = shop([
        {"name": "#1", "createdAt": datetime(2026, 11, 2)},
        {"name": "#2", "brand": "B", "channel": "paid_search", "createdAt": datetime(2026, 12, 2)},
    ])
    assert curve(con) == {("A", "video"): [59.0, 118.0]}
