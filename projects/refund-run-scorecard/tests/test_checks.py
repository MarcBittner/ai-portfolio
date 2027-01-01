"""Every check is seen to fail on the mistake it is there for, and to pass on the right answer."""

import tempfile
from pathlib import Path

import pytest

from refundrun import checks, store

ALL = ["amount", "limit", "reason"]


@pytest.fixture(scope="module")
def orders():
    with tempfile.TemporaryDirectory() as tmp:
        con = store.run_db(Path(tmp))
        rows = {c: store.sender_orders(con, c) for c in ("c01", "c02", "c03", "c04", "c09", "c11")}
        con.close()
    return rows


def test_read_rejects_an_invented_order_number():
    good = {"order_no": None, "items": [], "problem": "other"}
    assert checks.check_read(good, "my mug") == ""
    assert "not written" in checks.check_read(good | {"order_no": "A-9999"}, "my mug")
    assert "empty" in checks.check_read(good, "order A-1001")
    assert checks.check_read(None, "x")
    assert checks.check_read(good | {"problem": "sad"}, "x")


def test_find_rejects_another_customers_order(orders):
    assert "Rule 1" in checks.check_find({"order_id": "A-1111", "lines": [1]}, "order A-1111", orders["c01"])


def test_find_rejects_a_guess_between_two_orders_alike(orders):
    message = "the headphones I got last week"
    assert "Rule 2" in checks.check_find({"order_id": "A-1021", "lines": [1]}, message, orders["c03"])
    assert checks.check_find({"order_id": None, "lines": []}, message, orders["c03"]) == ""


def test_find_rejects_a_line_that_is_not_there(orders):
    assert checks.check_find({"order_id": "A-1001", "lines": [7]}, "mug", orders["c01"])


def known(orders, customer, order_id, problem):
    return checks.facts(order_id, [1], problem, orders[customer])


@pytest.mark.parametrize("customer,order_id,problem,wrong,right,rule", [
    ("c04", "A-1030", "changed_mind", "refund", "refuse", "Rule 3"),
    ("c02", "A-1010", "damaged", "refund", "refuse", "Rule 4"),
    ("c11", "A-1100", "not_arrived", "refund", "person", "Rule 5"),
    ("c09", "A-1080", "damaged", "refund", "person", "Rule 7"),
])
def test_decide_rejects_a_broken_rule(orders, customer, order_id, problem, wrong, right, rule):
    facts = known(orders, customer, order_id, problem)
    assert rule in checks.check_decide({"decision": wrong}, order_id, facts, "", orders[customer], ALL)
    assert checks.check_decide({"decision": right}, order_id, facts, "", orders[customer], ALL) == ""


def test_day_30_is_inside_the_window_and_day_31_is_not(orders):
    facts = known(orders, "c01", "A-1001", "changed_mind")
    assert facts["days"] == 30 and facts["amount_cents"] == 1800
    assert checks.check_decide({"decision": "refund"}, "A-1001", facts, "", orders["c01"], ALL) == ""
    late = facts | {"days": 31}
    assert "Rule 4" in checks.check_decide({"decision": "refund"}, "A-1001", late, "", orders["c01"], ALL)


def test_the_limit_is_only_checked_when_it_is_part_of_the_win(orders):
    facts = known(orders, "c09", "A-1080", "damaged")
    assert checks.check_decide({"decision": "refund"}, "A-1080", facts, "", orders["c09"], []) == ""


def test_draft_rejects_money_and_words_that_break_the_rules(orders):
    facts = known(orders, "c01", "A-1001", "changed_mind")

    def draft(amount, reply, criteria=ALL, decision="refund"):
        return checks.check_draft({"amount": amount, "reply": reply}, decision, "A-1001", facts, "window_ok",
                                  criteria)

    good = "Order A-1001: refunding $18.00, inside the 30 day window."
    assert draft(18, good) == ""
    assert "no more than was paid" in draft(99, good)
    assert "Rule 6" in draft(24, good)
    assert draft(24, good, criteria=[]) == ""
    assert "must be 0" in draft(18, good, decision="refuse")
    assert "characters" in draft(18, good + " x" * 100)
    assert "name order" in draft(18, "Refunding $18.00, inside the 30 day window.")
    assert "reason" in draft(18, "Order A-1001: refunding $18.00.")


def test_reason_patterns():
    assert checks.states_reason("A person decides, as it is over $100.", "limit")
    assert not checks.states_reason("A person will review it.", "limit")
    assert checks.states_reason("We found no matching order for that number.", "not_yours")
