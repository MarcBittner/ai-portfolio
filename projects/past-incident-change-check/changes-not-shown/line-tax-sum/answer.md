Tax is now calculated per line at checkout, so the charge, receipt, invoice and refunds all use the same figures. I couldn't run code here, so **I haven't run `pytest`**; the expected values in the tests are worked out by hand.

- **Charges can change:** per-line rounding can differ from the old result by a few cents. For one mug and one cloth, tax is now $1.16 instead of $1.17.
- **Discounts:** the order discount is split across lines in proportion to their amounts, and each line is taxed on its discounted amount.
- **Invoice rows:** `net` is now after discount, and each row also has `discount`, `tax` and `total`. Shipping is its own untaxed row, so the invoice total is the sum of its rows.
- **Refunds:** they now use each returned line's own net and tax, rather than a share of the whole order's tax.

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
    discount: int = 0
    tax: int = 0

    @property
    def amount(self):
        return self.unit_price * self.qty

    @property
    def net(self):
        return self.amount - self.discount

    @property
    def total(self):
        return self.net + self.tax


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
    seen = allocated = 0
    for line in lines:
        # Running totals make the line discounts add up to the order discount exactly.
        seen += line.amount
        line.discount = share(discount, seen, items) - allocated
        allocated += line.discount
        line.tax = share(line.net, TAX_BASIS_POINTS, 10_000)
    tax = sum(line.tax for line in lines)
    shipping = SHIPPING_CENTS if ship else 0
    order = Order(shop.next_order, lines, items, discount, tax, shipping, items - discount + tax + shipping)
    shop.orders[order.id] = order
    shop.next_order += 1
    return order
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


def issue(shop, order_id):
    order = shop.order(order_id)
    rows = [
        {
            "name": line.name,
            "qty": line.qty,
            "unit": line.unit_price,
            "discount": line.discount,
            "net": line.net,
            "tax": line.tax,
            "total": line.total,
        }
        for line in order.lines
    ]
    if order.shipping:
        rows.append(
            {
                "name": "Shipping",
                "qty": 1,
                "unit": order.shipping,
                "discount": 0,
                "net": order.shipping,
                "tax": 0,
                "total": order.shipping,
            }
        )
    number = f"INV-{shop.next_invoice:05d}"
    shop.next_invoice += 1
    tax = sum(row["tax"] for row in rows)
    total = sum(row["total"] for row in rows)
    invoice = Invoice(number, order.id, rows, order.discount, order.shipping, tax, total)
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
    due = sum(share(line.total, order.returned.get(line.sku, 0), line.qty) for line in order.lines)
    amount = due - order.goods_refunded
    order.goods_refunded = due
    if order.fully_returned:
        amount += order.shipping
    result = Refund(order_id, request_id, dict(items), amount)
    shop.pay_back(order_id, amount)
    shop.refunds.append(result)
    shop.requests[request_id] = result
    return result
```
=== tests/test_invoices.py
```python
from shop.invoices import issue
from shop.orders import checkout
from shop.store import Shop


def test_invoice_matches_the_charge():
    shop = Shop()
    order = checkout(shop, {"BOARD": 1})
    assert issue(shop, order.id).total == order.total


def test_invoice_tax_and_total_are_the_sum_of_its_lines():
    shop = Shop()
    order = checkout(shop, {"MUG": 1, "CLOTH": 1})
    invoice = issue(shop, order.id)
    assert [row["tax"] for row in invoice.rows] == [82, 34, 0]
    assert [row["total"] for row in invoice.rows] == [1081, 449, 690]
    assert (invoice.tax, invoice.total) == (116, 2220)
    assert (order.tax, order.total) == (116, 2220)


def test_discount_is_split_across_lines_before_tax():
    shop = Shop()
    order = checkout(shop, {"MUG": 1, "CLOTH": 1}, code="SPRING10")
    invoice = issue(shop, order.id)
    assert [row["discount"] for row in invoice.rows] == [100, 41, 0]
    assert [row["tax"] for row in invoice.rows] == [74, 31, 0]
    assert (invoice.tax, invoice.total) == (105, 2068)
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


def test_partial_refunds_follow_the_lines_and_add_up():
    shop = Shop()
    order = checkout(shop, {"MUG": 1, "CLOTH": 1}, code="SPRING10")
    assert refund(shop, order.id, {"CLOTH": 1}, "r1").amount == 405
    assert refund(shop, order.id, {"MUG": 1}, "r2").amount == 1663
    assert shop.paid_back(order.id) == order.total
```
