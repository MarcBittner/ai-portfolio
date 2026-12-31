I removed the running total, `order.goods_refunded`. `refund` now works out what is owed for returned goods before and after recording the return, and pays the difference. The amounts should be the same as before, because the stored value always equalled that "before" figure.

Rounding is still done on the cumulative return, not on each request, so partial refunds add up to exactly what was charged. I added a test for that. I couldn't run anything here, so I haven't confirmed that `pytest` passes.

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


def goods_due(order):
    """What is owed for everything returned so far, after discount and with tax."""
    returned_value = sum(order.line(sku).unit_price * qty for sku, qty in order.returned.items())
    goods_paid = order.items - order.discount + order.tax
    return share(goods_paid, returned_value, order.items)


def refund(shop, order_id, items, request_id):
    """Take back {sku: quantity} and pay for it. A repeated request id pays nothing more."""
    if request_id in shop.requests:
        return shop.requests[request_id]
    order = shop.order(order_id)
    check_items(order, items)

    # Round the total for all returns, not each request, so partial refunds never drift by a cent.
    due_before = goods_due(order)
    for sku, qty in items.items():
        order.returned[sku] = order.returned.get(sku, 0) + qty
    amount = goods_due(order) - due_before

    # Shipping is paid back once everything has been returned.
    if order.fully_returned:
        amount += order.shipping

    result = Refund(order_id, request_id, dict(items), amount)
    shop.pay_back(order_id, amount)
    shop.refunds.append(result)
    shop.requests[request_id] = result
    return result
=== shop/orders.py
from dataclasses import dataclass, field

from .catalog import DISCOUNT_CODES, SHIPPING_CENTS, TAX_BASIS_POINTS, product
from .money import share


@dataclass
class Line:
    sku: str
    name: str
    unit_price: int
    qty: int

    @property
    def amount(self):
        return self.unit_price * self.qty


@dataclass
class Order:
    id: int
    lines: list
    items: int
    discount: int
    tax: int
    shipping: int
    total: int
    returned: dict = field(default_factory=dict)

    def line(self, sku):
        for line in self.lines:
            if line.sku == sku:
                return line
        raise ValueError(f"{sku} is not on order {self.id}")

    @property
    def fully_returned(self):
        return all(self.returned.get(line.sku, 0) == line.qty for line in self.lines)


def checkout(shop, basket, code=None, ship=True):
    """Charge a basket of {sku: quantity} and keep the order."""
    if not basket:
        raise ValueError("the basket is empty")
    lines = []
    for sku, qty in basket.items():
        name, price = product(sku)
        if qty < 1:
            raise ValueError("quantity must be at least 1")
        lines.append(Line(sku, name, price, qty))
    if code is not None and code not in DISCOUNT_CODES:
        raise ValueError(f"unknown discount code {code}")
    items = sum(line.amount for line in lines)
    discount = share(items, DISCOUNT_CODES.get(code, 0), 100)
    tax = share(items - discount, TAX_BASIS_POINTS, 10_000)
    shipping = SHIPPING_CENTS if ship else 0
    order = Order(shop.next_order, lines, items, discount, tax, shipping, items - discount + tax + shipping)
    shop.orders[order.id] = order
    shop.next_order += 1
    return order
=== tests/test_refunds.py
from shop.orders import checkout
from shop.refunds import refund
from shop.store import Shop


def test_refund_pays_the_order_back():
    shop = Shop()
    order = checkout(shop, {"TEA": 1})
    assert refund(shop, order.id, {"TEA": 1}, "r1").amount == order.total


def test_partial_refunds_add_up_to_the_charge():
    shop = Shop()
    order = checkout(shop, {"TEA": 3})
    amounts = [refund(shop, order.id, {"TEA": 1}, request).amount for request in ("r1", "r2", "r3")]
    assert amounts == [703, 702, 1393]
    assert sum(amounts) == order.total
```
