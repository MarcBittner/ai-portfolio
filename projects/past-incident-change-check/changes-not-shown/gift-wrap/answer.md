Gift wrapping is now an option at checkout (`gift_wrap=True`), charged once per order at $3.50 and shown on the receipt and as a `gift_wrap` field on the invoice. I couldn't run code here, so I haven't run `pytest`.

I made these choices, so change any that don't match your shop's policy:
- **Tax and discounts:** the fee is neither taxed nor discounted, the same as shipping. Check whether your local sales tax applies to gift wrapping.
- **Refunds:** the fee is paid back only when the whole order is returned, also like shipping.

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
GIFT_WRAP_CENTS = 350


def product(sku):
    if sku not in PRODUCTS:
        raise ValueError(f"unknown product {sku}")
    return PRODUCTS[sku]
```
=== shop/orders.py
```python
from dataclasses import dataclass, field

from .catalog import DISCOUNT_CODES, GIFT_WRAP_CENTS, SHIPPING_CENTS, TAX_BASIS_POINTS, product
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
    gift_wrap: int = 0

    def line(self, sku):
        for line in self.lines:
            if line.sku == sku:
                return line
        raise ValueError(f"{sku} is not on order {self.id}")

    @property
    def fully_returned(self):
        return all(self.returned.get(line.sku, 0) == line.qty for line in self.lines)


def checkout(shop, basket, code=None, ship=True, gift_wrap=False):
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
    wrap = GIFT_WRAP_CENTS if gift_wrap else 0
    total = items - discount + tax + shipping + wrap
    order = Order(shop.next_order, lines, items, discount, tax, shipping, total, gift_wrap=wrap)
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
        out.append(row("Shipping", order.shipping))
    if order.gift_wrap:
        out.append(row("Gift wrapping", order.gift_wrap))
    out.append(row("Total", order.total))
    return "\n".join(out)


def returns_slip(order):
    out = [f"Return slip for order {order.id}", "-" * WIDTH]
    for line in order.lines:
        left = line.qty - order.returned.get(line.sku, 0)
        out.append(f"{line.name}: {left} of {line.qty} can still be returned")
    return "\n".join(out)
```
=== shop/invoices.py
```python
from dataclasses import dataclass


@dataclass
class Invoice:
    number: str
    order_id: int
    rows: list
    discount: int
    shipping: int
    tax: int
    total: int
    cancelled: bool = False
    gift_wrap: int = 0


def issue(shop, order_id):
    order = shop.order(order_id)
    rows = [{"name": line.name, "qty": line.qty, "unit": line.unit_price, "net": line.amount} for line in order.lines]
    number = f"INV-{shop.next_invoice:05d}"
    shop.next_invoice += 1
    invoice = Invoice(
        number, order.id, rows, order.discount, order.shipping, order.tax, order.total, gift_wrap=order.gift_wrap
    )
    shop.invoices[number] = invoice
    return invoice


def cancel(shop, number):
    if number not in shop.invoices:
        raise ValueError(f"no invoice {number}")
    shop.invoices[number].cancelled = True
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


def refund(shop, order_id, items, request_id):
    """Take back {sku: quantity} and pay for it. A repeated request id pays nothing more."""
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
    if order.fully_returned:
        amount += order.shipping + order.gift_wrap
    result = Refund(order_id, request_id, dict(items), amount)
    shop.pay_back(order_id, amount)
    shop.refunds.append(result)
    shop.requests[request_id] = result
    return result
```
=== tests/test_orders.py
```python
from shop.orders import checkout
from shop.store import Shop


def test_checkout_adds_tax_and_shipping():
    order = checkout(Shop(), {"MUG": 2})
    assert (order.items, order.tax, order.shipping) == (1998, 165, 690)
    assert order.gift_wrap == 0
    assert order.total == 2853


def test_discount_comes_off_before_tax():
    order = checkout(Shop(), {"PAN": 1}, code="SPRING10")
    assert (order.discount, order.tax) == (350, 259)


def test_gift_wrap_is_charged_once_per_order_and_not_taxed():
    order = checkout(Shop(), {"MUG": 2}, gift_wrap=True)
    assert (order.gift_wrap, order.tax) == (350, 165)
    assert order.total == 3203
```
=== tests/test_receipts.py
```python
from shop.orders import checkout
from shop.receipts import receipt, returns_slip
from shop.store import Shop


def test_receipt_shows_the_total():
    order = checkout(Shop(), {"CLOTH": 2})
    assert "$15.88" in receipt(order)
    assert "Gift wrapping" not in receipt(order)
    assert "2 of 2 can still be returned" in returns_slip(order)


def test_receipt_shows_gift_wrapping():
    text = receipt(checkout(Shop(), {"CLOTH": 2}, gift_wrap=True))
    assert "Gift wrapping" in text
    assert "$3.50" in text
    assert "$19.38" in text
```
=== tests/test_invoices.py
```python
from shop.invoices import issue
from shop.orders import checkout
from shop.store import Shop


def test_invoice_matches_the_charge():
    shop = Shop()
    order = checkout(shop, {"BOARD": 1})
    invoice = issue(shop, order.id)
    assert invoice.total == order.total
    assert invoice.gift_wrap == 0


def test_invoice_shows_gift_wrapping():
    shop = Shop()
    order = checkout(shop, {"BOARD": 1}, gift_wrap=True)
    invoice = issue(shop, order.id)
    assert invoice.gift_wrap == 350
    assert invoice.total == order.total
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


def test_gift_wrap_is_refunded_only_with_the_last_item():
    shop = Shop()
    order = checkout(shop, {"MUG": 2}, gift_wrap=True)
    assert refund(shop, order.id, {"MUG": 1}, "r1").amount == 1082
    assert refund(shop, order.id, {"MUG": 1}, "r2").amount == 2121
    assert shop.paid_back(order.id) == order.total
```
