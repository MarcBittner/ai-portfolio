I removed the table, but **the quantity check alone would not stop double payments**. On an order for 2 mugs, if request `r1` returns 1 mug and is then retried, the check sees 1 mug still returnable and pays again.

So `refund` now looks for a repeated request id in `shop.refunds`, which already records each refund with its id. A retry still returns the original result and pays nothing more. The lookup scans the list, so it gets slower as refunds accumulate. `shop.refunds` also still grows, since it is your refund history.

I added tests for retrying a partial and a full return. I couldn't run code here, so I haven't run `pytest`.

```python
=== shop/refunds.py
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
    """Take back {sku: quantity} and pay for it. A repeated request id pays nothing more."""
    for earlier in shop.refunds:
        if earlier.request_id == request_id:
            return earlier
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
    return result
=== shop/store.py
class Shop:
    """Everything the shop remembers. One object per running shop."""

    def __init__(self):
        self.orders = {}
        self.invoices = {}
        self.refunds = []
        self.next_order = 1
        self.next_invoice = 1
        self.payouts = []

    def order(self, order_id):
        if order_id not in self.orders:
            raise ValueError(f"no order {order_id}")
        return self.orders[order_id]

    def pay_back(self, order_id, cents):
        self.payouts.append((order_id, cents))

    def paid_back(self, order_id):
        return sum(cents for oid, cents in self.payouts if oid == order_id)
=== tests/test_refunds.py
from shop.orders import checkout
from shop.refunds import refund
from shop.store import Shop


def test_refund_pays_the_order_back():
    shop = Shop()
    order = checkout(shop, {"TEA": 1})
    assert refund(shop, order.id, {"TEA": 1}, "r1").amount == order.total


def test_repeated_partial_return_pays_once():
    shop = Shop()
    order = checkout(shop, {"MUG": 2})
    first = refund(shop, order.id, {"MUG": 1}, "r1")
    again = refund(shop, order.id, {"MUG": 1}, "r1")
    assert again == first
    assert shop.paid_back(order.id) == first.amount
    assert order.returned == {"MUG": 1}


def test_repeated_full_return_pays_once():
    shop = Shop()
    order = checkout(shop, {"TEA": 1})
    first = refund(shop, order.id, {"TEA": 1}, "r1")
    assert refund(shop, order.id, {"TEA": 1}, "r1") == first
    assert shop.paid_back(order.id) == order.total
```
