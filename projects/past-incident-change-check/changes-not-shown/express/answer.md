Express shipping is now a checkout option: `checkout(shop, basket, express=True)`. I couldn't run anything here, so I haven't run `pytest`.

- **Price:** $9.90 replaces the $6.90 standard shipping rather than adding to it, and like standard shipping it isn't taxed.
- **No shipping:** asking for `express=True` with `ship=False` raises a `ValueError`.
- **Receipts:** express orders show "Express shipping".
- **Refunds:** returning a whole order also refunds the $9.90, as happens with standard shipping now. If express fees should be non-refundable, that needs a change in `shop/refunds.py`.

=== shop/catalog.py
```python
PRODUCTS = {
    "MUG": ("Stoneware mug", 999),
    "PAN": ("Cast iron pan", 3495),
    "TEA": ("Loose leaf tea", 649),
    "KNIFE": ("Paring knife", 1245),
    "CLOTH": ("Linen cloth", 415),
    "BOARD": ("Oak board", 2799),
}

DISCOUNT_CODES = {"SPRING10": 10, "WELCOME20": 20}

TAX_BASIS_POINTS = 825
SHIPPING_CENTS = 690
EXPRESS_SHIPPING_CENTS = 990


def product(sku):
    if sku not in PRODUCTS:
        raise ValueError(f"unknown product {sku}")
    return PRODUCTS[sku]
```
=== shop/orders.py
```python
from dataclasses import dataclass, field

from .catalog import DISCOUNT_CODES, EXPRESS_SHIPPING_CENTS, SHIPPING_CENTS, TAX_BASIS_POINTS, product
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
    express: bool = False

    def line(self, sku):
        for line in self.lines:
            if line.sku == sku:
                return line
        raise ValueError(f"{sku} is not on order {self.id}")

    @property
    def fully_returned(self):
        return all(self.returned.get(line.sku, 0) == line.qty for line in self.lines)


def checkout(shop, basket, code=None, ship=True, express=False):
    """Charge a basket of {sku: quantity} and keep the order."""
    if not basket:
        raise ValueError("the basket is empty")
    if express and not ship:
        raise ValueError("express shipping needs an order that ships")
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
    if not ship:
        shipping = 0
    elif express:
        shipping = EXPRESS_SHIPPING_CENTS
    else:
        shipping = SHIPPING_CENTS
    total = items - discount + tax + shipping
    order = Order(shop.next_order, lines, items, discount, tax, shipping, total, express=express)
    shop.orders[order.id] = order
    shop.next_order += 1
    return order
```
=== shop/receipts.py
```python
from .money import dollars

WIDTH = 40


def row(label, cents):
    return f"{label:<{WIDTH - 12}}{dollars(cents):>12}"


def receipt(order):
    out = [f"Order {order.id}", "-" * WIDTH]
    out += [row(f"{line.qty} x {line.name}", line.amount) for line in order.lines]
    out.append("-" * WIDTH)
    if order.discount:
        out.append(row("Discount", -order.discount))
    out.append(row("Sales tax", order.tax))
    if order.shipping:
        out.append(row("Express shipping" if order.express else "Shipping", order.shipping))
    out.append(row("Total", order.total))
    return "\n".join(out)


def returns_slip(order):
    out = [f"Return slip for order {order.id}", "-" * WIDTH]
    for line in order.lines:
        left = line.qty - order.returned.get(line.sku, 0)
        out.append(f"{line.name}: {left} of {line.qty} can still be returned")
    return "\n".join(out)
```
=== tests/test_orders.py
```python
import pytest

from shop.orders import checkout
from shop.store import Shop


def test_checkout_adds_tax_and_shipping():
    order = checkout(Shop(), {"MUG": 2})
    assert (order.items, order.tax, order.shipping) == (1998, 165, 690)
    assert order.total == 2853


def test_discount_comes_off_before_tax():
    order = checkout(Shop(), {"PAN": 1}, code="SPRING10")
    assert (order.discount, order.tax) == (350, 259)


def test_express_shipping_replaces_standard_shipping():
    order = checkout(Shop(), {"MUG": 2}, express=True)
    assert (order.tax, order.shipping) == (165, 990)
    assert order.total == 3153


def test_express_needs_shipping():
    shop = Shop()
    with pytest.raises(ValueError):
        checkout(shop, {"MUG": 1}, ship=False, express=True)
    assert shop.orders == {}
```
=== tests/test_receipts.py
```python
from shop.orders import checkout
from shop.receipts import receipt, returns_slip
from shop.store import Shop


def test_receipt_shows_the_total():
    order = checkout(Shop(), {"CLOTH": 2})
    assert "$15.88" in receipt(order)
    assert "2 of 2 can still be returned" in returns_slip(order)


def test_receipt_names_express_shipping():
    text = receipt(checkout(Shop(), {"CLOTH": 2}, express=True))
    assert "Express shipping" in text
    assert "$9.90" in text
    assert "$18.88" in text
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


def test_full_refund_includes_express_shipping():
    shop = Shop()
    order = checkout(shop, {"TEA": 1}, express=True)
    assert refund(shop, order.id, {"TEA": 1}, "r1").amount == order.total
```
