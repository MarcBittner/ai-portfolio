The shipping fee is now refunded in full with the first return on an order, and later returns don't pay it again. I couldn't run code here, so I haven't run `pytest`.

=== shop/refunds.py
```python
from dataclasses import dataclass

from .money import share


@dataclass
class Refund:
    order_id: int
    request_id: str
    items: dict
    amount: int


def check_items(order, items):
    if not items:
        raise ValueError("nothing to return")
    for sku, qty in items.items():
        left = order.line(sku).qty - order.returned.get(sku, 0)
        if qty < 1 or qty > left:
            raise ValueError(f"only {left} of {sku} can still be returned")


def refund(shop, order_id, items, request_id):
    """Take back {sku: quantity} and pay for it. A repeated request id pays nothing more.

    The first return on an order also pays back its shipping fee.
    """
    if request_id in shop.requests:
        return shop.requests[request_id]
    order = shop.order(order_id)
    check_items(order, items)
    first_return = not order.returned
    for sku, qty in items.items():
        order.returned[sku] = order.returned.get(sku, 0) + qty
    back = sum(order.line(sku).unit_price * qty for sku, qty in order.returned.items())
    due = share(order.items - order.discount + order.tax, back, order.items)
    amount = due - order.goods_refunded
    order.goods_refunded = due
    if first_return:
        amount += order.shipping
    result = Refund(order_id, request_id, dict(items), amount)
    shop.pay_back(order_id, amount)
    shop.refunds.append(result)
    shop.requests[request_id] = result
    return result
```
=== tests/test_refunds.py
```python
from shop.orders import checkout
from shop.refunds import refund
from shop.store import Shop


def test_refund_pays_the_order_back():
    shop = Shop()
    order = checkout(shop, {"TEA": 1})
    assert refund(shop, order.id, {"TEA": 1}, "r1").amount == order.total


def test_first_partial_return_pays_shipping_once():
    shop = Shop()
    order = checkout(shop, {"MUG": 2})
    assert refund(shop, order.id, {"MUG": 1}, "r1").amount == 1082 + 690
    assert refund(shop, order.id, {"MUG": 1}, "r2").amount == 1081
    assert shop.paid_back(order.id) == order.total


def test_repeated_request_does_not_pay_shipping_again():
    shop = Shop()
    order = checkout(shop, {"MUG": 2})
    first = refund(shop, order.id, {"MUG": 1}, "r1")
    assert refund(shop, order.id, {"MUG": 1}, "r1") == first
    assert shop.paid_back(order.id) == 1772


def test_no_shipping_refund_when_none_was_charged():
    shop = Shop()
    order = checkout(shop, {"MUG": 2}, ship=False)
    assert refund(shop, order.id, {"MUG": 1}, "r1").amount == 1082
```
