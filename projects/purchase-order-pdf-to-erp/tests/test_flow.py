import copy

import pytest

from poerp.data import MAILS


def params(mail, **changes):
    order = copy.deepcopy(MAILS[mail][1])
    order.update(changes)
    return order


def erp_orders(desk, tenant="a"):
    return desk.erp.orders(tenant)


def test_clean_lines_go_to_the_erp_and_the_held_line_follows_once_settled(desk):
    out = desk.receive("a", "m1", params("m1"))
    assert out["outcome"] == "posted"
    [order] = erp_orders(desk)
    assert len(order["lines"]) == 11 and order["number"].startswith("SO-")
    desk.decide("a", out["key"], 7, "agreed_price")
    [after] = erp_orders(desk)
    assert after["number"] == order["number"] and len(after["lines"]) == 12


def test_the_same_mail_twice_makes_one_order(desk):
    desk.receive("a", "m2", params("m2"))
    out = desk.receive("a", "m3", params("m3"))
    assert out["outcome"] == "duplicate"
    assert len(erp_orders(desk)) == 1


def test_a_revision_changes_the_open_order_and_names_the_lines(desk):
    desk.receive("a", "m2", params("m2"))
    out = desk.receive("a", "m4", params("m4"))
    assert out["outcome"] == "revised"
    assert out["changes"] == ["Line 2: quantity 15 is now 25"]
    [order] = erp_orders(desk)
    assert order["revision"] == 2 and order["lines"][1]["qty"] == 25
    assert desk.receive("a", "m2", params("m2"))["outcome"] == "old_revision"
    assert erp_orders(desk)[0]["lines"][1]["qty"] == 25


def test_same_po_other_content_without_a_new_revision_is_refused(desk):
    desk.receive("a", "m2", params("m2"))
    changed = params("m2")
    changed["lines"][0][1] = 11
    out = desk.receive("a", "m2", changed)
    assert out["outcome"] == "conflict" and out["changes"] == ["Line 1: quantity 10 is now 11"]
    assert erp_orders(desk)[0]["lines"][0]["qty"] == 10


def test_stock_reserved_by_an_earlier_order_counts_for_the_next(desk):
    desk.receive("a", "m1", params("m1"))
    out = desk.receive("a", "m5", params("m5"))
    assert "55 boxes" in desk.order("a", out["key"])["result"]["lines"][0]["holds"][0]["reason"]


def test_orders_wait_while_the_erp_takes_none_and_then_arrive_once(desk):
    desk.erp.set_down("a", True)
    out = desk.receive("a", "m2", params("m2"))
    assert out["outcome"] == "waiting" and erp_orders(desk) == []
    assert desk.receive("a", "m3", params("m3"))["outcome"] == "duplicate"
    desk.erp.set_down("a", False)
    desk.flush("a")
    desk.flush("a")
    assert len(erp_orders(desk)) == 1
    assert desk.order("a", out["key"])["erp_number"] == erp_orders(desk)[0]["number"]


def test_a_whole_held_order_puts_nothing_in_the_erp(desk):
    assert desk.receive("a", "m8", params("m8"))["outcome"] == "held_whole"
    assert erp_orders(desk) == []


def test_two_visitors_do_not_see_each_other_and_reset_clears_one(desk):
    desk.receive("a", "m2", params("m2"))
    desk.receive("b", "m2", params("m2"))
    assert len(erp_orders(desk, "a")) == len(erp_orders(desk, "b")) == 1
    desk.reset("a")
    assert erp_orders(desk, "a") == [] and len(erp_orders(desk, "b")) == 1


def test_a_settled_line_cannot_be_settled_in_a_way_that_was_not_offered(desk):
    out = desk.receive("a", "m1", params("m1"))
    with pytest.raises(ValueError):
        desk.decide("a", out["key"], 1, "agreed_price")
    with pytest.raises(ValueError):
        desk.decide("a", out["key"], 7, "ship_stock")
