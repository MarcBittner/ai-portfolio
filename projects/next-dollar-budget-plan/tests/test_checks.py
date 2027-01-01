from datetime import datetime, timedelta

import pytest
from helpers import shop

from nextdollar import checks, weeks

T = datetime(2026, 12, 2, 10)


def kinds(con):
    return sorted({f["kind"] for f in checks.run(con)})


def pair(**browser):
    return [{"event_time": T}, {"source": "browser", "event_time": T} | browser]


def test_same_name_and_id_within_48_hours_is_one_purchase():
    con = shop([{}], pair(event_time=T + timedelta(hours=47)))
    assert kinds(con) == []
    assert checks.platform_claim(con) == {("A", "paid_social"): 1}


@pytest.mark.parametrize("change,kind", [
    ({"event_id": None}, "copy_without_id"),
    ({"event_name": "purchase"}, "names_differ"),
    ({"event_time": T + timedelta(hours=49)}, "too_far_apart"),
    ({"event_id": "other"}, "ids_differ"),
])
def test_copies_that_do_not_merge_are_counted_twice_and_named(change, kind):
    con = shop([{}], pair(**change))
    assert kinds(con) == [kind]
    assert checks.platform_claim(con) == {("A", "paid_social"): 2}
    assert checks.corrected_claim(con) == {("A", "paid_social"): 1}


@pytest.mark.parametrize("order,kind", [
    ({"cancelledAt": T}, "cancelled_counted"),
    ({"test": True}, "test_counted"),
])
def test_orders_that_do_not_count(order, kind):
    assert kinds(shop([order], [{}])) == [kind]
    assert checks.corrected_claim(shop([order], [{}])) == {}


def test_a_renewal_is_not_a_new_customer():
    con = shop([{"name": "#0", "createdAt": T - timedelta(days=30)}, {"renewal": True}], [{}])
    assert kinds(con) == ["renewal_as_new"]


def test_new_to_a_brand_is_not_new_to_the_company():
    con = shop([{"name": "#0", "brand": "B", "createdAt": T - timedelta(days=30)}, {}], [{}])
    assert kinds(con) == ["other_brand_as_new"]


def test_a_refund_the_order_does_not_carry():
    assert kinds(shop([{}], refunds=[("#1", T + timedelta(days=40), 20.0)])) == ["refund_missing"]
    assert kinds(shop([{"totalRefundedSet": 20.0}], refunds=[("#1", T, 20.0)])) == []


def test_a_marketplace_order_has_no_customer():
    assert kinds(shop([{"salesChannel": "marketplace"}])) == ["marketplace_customer"]
    assert kinds(shop([{"salesChannel": "marketplace", "customer": None}])) == []


def test_forty_weeks_against_the_answers_written_first():
    result = weeks.run()
    assert result["weeks"] == 40 and result["planted"] == 18
    assert result["caught"] == 17 and result["missed"] == 1 and result["false_alarms"] == 0
    missed = [w for w in result["table"] if w["outcome"] == "missed"]
    assert missed[0]["planted"] == "renewal_unmarked"
