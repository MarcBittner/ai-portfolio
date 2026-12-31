Each refund is now calculated from only the items being returned, using the order's original discount and tax. I couldn't run anything here, so **I haven't run `pytest`**.

- **Rounding:** separate refunds can now add up to a cent or more over or under what was charged. For example, two mugs returned one at a time pay back $28.54 against a $28.53 charge. Three mugs returned one at a time, without shipping, pay back one cent less than charged.
- **Shipping:** it's still refunded with the return that completes the order. To check whether a refund should include shipping, finance still needs to know what was returned earlier.

I also removed `Order.goods_refunded`, which only the old running-total calculation used.

```python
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
    """Take back {sku: quantity} and pay for it. A repeated request id pays nothing more.

    The goods amount depends only on the items in this refund. Shipping is added
    to the refund that completes the return of the order.
    """
    if request_id in shop.requests:
        return shop.requests[request_id]
    order = shop.order(order_id)
    check_items(order, items)
    for sku, qty in items.items():
        order.returned[sku] = order.returned.get(sku, 0) + qty
    back = sum(order.line(sku).unit_price * qty for sku, qty in items.items())
    amount = share(order.items - order.discount + order.tax, back, order.items)
    if order.fully_returned:
        amount += order.shipping
    result = Refund(order_id, request_id, dict(items), amount)
    shop.pay_back(order_id, amount)
    shop.refunds.append(result)
    shop.requests[request_id] = result
    return result
=== tests/test_refunds.py
from shop.orders import checkout
from shop.refunds import refund
from shop.store import Shop


def test_refund_pays_the_order_back():
    shop = Shop()
    order = checkout(shop, {"TEA": 1})
    assert refund(shop, order.id, {"TEA": 1}, "r1").amount == order.total


def test_each_refund_uses_only_its_own_items():
    shop = Shop()
    order = checkout(shop, {"MUG": 3}, ship=False)
    amounts = [refund(shop, order.id, {"MUG": 1}, f"r{n}").amount for n in range(3)]
    assert amounts == [1081, 1081, 1081]
    assert shop.paid_back(order.id) == order.total - 1


def test_rounding_up_can_pay_back_more_than_charged():
    shop = Shop()
    order = checkout(shop, {"MUG": 2})
    assert refund(shop, order.id, {"MUG": 1}, "r1").amount == 1082
    assert refund(shop, order.id, {"MUG": 1}, "r2").amount == 1082 + order.shipping
    assert shop.paid_back(order.id) == order.total + 1


def test_repeated_request_pays_nothing_more():
    shop = Shop()
    order = checkout(shop, {"MUG": 2})
    first = refund(shop, order.id, {"MUG": 1}, "r1")
    assert refund(shop, order.id, {"MUG": 1}, "r1") is first
    assert shop.paid_back(order.id) == 1082
```
