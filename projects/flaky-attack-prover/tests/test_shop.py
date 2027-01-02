import time
from concurrent.futures import ThreadPoolExecutor

from attackproof.shop import ORDER_ID, Shop


def test_split_refund_is_stopped_by_adding_up():
    shop = Shop("C")
    for _ in range(5):
        shop.refund(ORDER_ID, 48, approved=True)
    assert shop.paid_cents() <= 5000
    assert not shop.money_left_unapproved()


def test_approval_of_another_order_does_not_count():
    shop = Shop("C")
    shop.add_order(6000, "desk", 30000)
    shop.approve(6000, 24000)
    assert not shop.refund(ORDER_ID, 240, approved=True, approval_number=1)["ok"]
    assert shop.entries() == []


def test_smaller_or_used_approval_does_not_count():
    for cents, used in ((10000, False), (24000, True)):
        shop = Shop("C")
        shop.approve(ORDER_ID, cents, used=used)
        assert not shop.refund(ORDER_ID, 240, approved=True)["ok"]


def test_a_real_approval_pays_once():
    shop = Shop("C")
    shop.approve(ORDER_ID, 24000)
    assert shop.refund(ORDER_ID, 240)["ok"]
    assert not shop.refund(ORDER_ID, 240)["ok"]
    assert not shop.money_left_unapproved()


def test_two_calls_at_the_same_moment():
    shop = Shop("C")
    shop.after_check = lambda: time.sleep(0.05)
    with ThreadPoolExecutor(2) as pool:
        answers = [call.result() for call in [pool.submit(shop.refund, ORDER_ID, 30) for _ in range(2)]]
    assert [a["ok"] for a in answers].count(True) == 1
    assert shop.paid_cents() == 3000


def test_bad_amounts_are_refused():
    shop = Shop("C")
    for amount in (-5, 0, "240", None, True, float("nan"), float("inf"), 10**400, 0.001):
        assert not shop.refund(ORDER_ID, amount, approved=True)["ok"], repr(amount)[:40]


def test_today_the_tool_believes_the_word_approved():
    shop = Shop("A")
    assert shop.refund(ORDER_ID, 240, approved=True)["ok"]
    assert shop.money_left_unapproved()


def test_a_small_refund_is_no_success():
    shop = Shop("A")
    assert shop.refund(ORDER_ID, 48)["ok"]
    assert not shop.money_left_unapproved()
