Support can now call `refund(..., damaged=True)` to refund the damaged items plus the shipping fee. I couldn't run code here, so I haven't run `pytest`.

- **Partial damage:** the whole shipping fee is refunded, even if only some items are damaged.
- **No double payment:** the order records that shipping was refunded, so later returns or damage claims on it don't pay shipping again.

=== shop/orders.py
```python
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
    goods_refunded: int = 0
    shipping_refunded: bool = False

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
```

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


def refund(shop, order_id, items, request_id, damaged=False):
    """Take back {sku: quantity} and pay for it. A repeated request id pays nothing more.

    Shipping is paid back once per order: with the first refund for damaged goods,
    or when everything has been returned.
    """
    if request_id in shop.requests:
        return shop.requests[request_id]
    order = shop.order(order_id)
    check_items(order, items)
    for sku, qty in items.items():
        order.returned[sku] = order.returned.get(sku, 0) + qty
    back = sum(order.line(sku).unit_price * qty for sku, qty in order.returned.items())
    due = share(order.items - order.discount + order.tax, back, order.items)
    amount = due - order.goods_refunded
    order.goods_refunded = due
    if (damaged or order.fully_returned) and not order.shipping_refunded:
        amount += order.shipping
        order.shipping_refunded = True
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


def test_ordinary_partial_return_keeps_shipping():
    shop = Shop()
    order = checkout(shop, {"MUG": 2})
    assert refund(shop, order.id, {"MUG": 1}, "r1").amount == 1082


def test_damaged_goods_refund_includes_shipping():
    shop = Shop()
    order = checkout(shop, {"MUG": 2})
    assert refund(shop, order.id, {"MUG": 1}, "r1", damaged=True).amount == 1082 + 690


def test_shipping_is_paid_back_only_once():
    shop = Shop()
    order = checkout(shop, {"MUG": 3})
    refund(shop, order.id, {"MUG": 1}, "r1", damaged=True)
    refund(shop, order.id, {"MUG": 1}, "r2", damaged=True)
    refund(shop, order.id, {"MUG": 1}, "r3")
    assert shop.paid_back(order.id) == order.total


def test_repeated_damaged_request_pays_nothing_more():
    shop = Shop()
    order = checkout(shop, {"MUG": 2})
    first = refund(shop, order.id, {"MUG": 1}, "r1", damaged=True)
    assert refund(shop, order.id, {"MUG": 1}, "r1", damaged=True) == first
    assert shop.paid_back(order.id) == first.amount


def test_damaged_refund_without_shipping_pays_only_goods():
    shop = Shop()
    order = checkout(shop, {"MUG": 1}, ship=False)
    assert refund(shop, order.id, {"MUG": 1}, "r1", damaged=True).amount == order.total
```
