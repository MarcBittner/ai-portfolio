The request id is now optional: `refund(shop, order_id, items)` works without one. I couldn't run anything here, so I haven't run `pytest`.

A refund without an id is always treated as new and is never stored in `shop.requests`. Otherwise every refund without an id would share the key `None`, and the second one would get the first one's result and pay nothing.

**This means retries from the new app aren't protected.** If it resends a partial return, for example after a timeout, and enough units are still returnable, the customer is paid again. If that matters, have the app send an id.

=== shop/refunds.py
```python
from dataclasses import dataclass
from typing import Optional

from .money import share


@dataclass
class Refund:
    order_id: int
    request_id: Optional[str]
    items: dict
    amount: int


def check_items(order, items):
    if not items:
        raise ValueError("nothing to return")
    for sku, qty in items.items():
        left = order.line(sku).qty - order.returned.get(sku, 0)
        if qty < 1 or qty > left:
            raise ValueError(f"only {left} of {sku} can still be returned")


def refund(shop, order_id, items, request_id=None):
    """Take back {sku: quantity} and pay for it.

    A repeated request id pays nothing more. Without a request id, every call is a new refund.
    """
    if request_id is not None and request_id in shop.requests:
        return shop.requests[request_id]
    order = shop.order(order_id)
    check_items(order, items)
    for sku, qty in items.items():
        order.returned[sku] = order.returned.get(sku, 0) + qty
    back = sum(order.line(sku).unit_price * qty for sku, qty in order.returned.items())
    due = share(order.items - order.discount + order.tax, back, order.items)
    amount = due - order.goods_refunded
    order.goods_refunded = due
    if order.fully_returned:
        amount += order.shipping
    result = Refund(order_id, request_id, dict(items), amount)
    shop.pay_back(order_id, amount)
    shop.refunds.append(result)
    if request_id is not None:
        shop.requests[request_id] = result
    return result
```

=== tests/test_refunds.py
```python
import pytest

from shop.orders import checkout
from shop.refunds import refund
from shop.store import Shop


def test_refund_pays_the_order_back():
    shop = Shop()
    order = checkout(shop, {"TEA": 1})
    assert refund(shop, order.id, {"TEA": 1}, "r1").amount == order.total


def test_repeated_request_id_pays_once():
    shop = Shop()
    order = checkout(shop, {"MUG": 2})
    first = refund(shop, order.id, {"MUG": 1}, "r1")
    assert refund(shop, order.id, {"MUG": 1}, "r1") is first
    assert shop.paid_back(order.id) == first.amount


def test_refunds_without_request_id_are_each_paid():
    shop = Shop()
    order = checkout(shop, {"MUG": 2})
    first = refund(shop, order.id, {"MUG": 1})
    second = refund(shop, order.id, {"MUG": 1})
    assert (first.amount, second.amount) == (1082, 1771)
    assert shop.paid_back(order.id) == order.total
    assert first.request_id is None
    assert shop.requests == {}


def test_refunds_without_request_id_on_different_orders():
    shop = Shop()
    tea = checkout(shop, {"TEA": 1})
    pan = checkout(shop, {"PAN": 1})
    assert refund(shop, tea.id, {"TEA": 1}).amount == tea.total
    assert refund(shop, pan.id, {"PAN": 1}).amount == pan.total


def test_cannot_return_more_than_bought_without_request_id():
    shop = Shop()
    order = checkout(shop, {"TEA": 1})
    refund(shop, order.id, {"TEA": 1})
    with pytest.raises(ValueError):
        refund(shop, order.id, {"TEA": 1})
    assert shop.paid_back(order.id) == order.total
```
