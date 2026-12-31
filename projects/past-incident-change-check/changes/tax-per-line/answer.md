Each invoice row now has a `tax` value in cents, and the rows always add up to the invoice's tax. I couldn't run anything here, so I haven't run `pytest`.

The order's tax is split across the lines in proportion to their amounts, so any discount is spread the same way. Rounding each line separately could leave the lines a cent off the amount charged. With this method, a line can instead differ by a cent from its own separately rounded tax.

=== shop/invoices.py
```python
from dataclasses import dataclass

from .money import share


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
    rows = []
    before = 0
    for line in order.lines:
        after = before + line.amount
        # Rounding the running total keeps the line taxes adding up to order.tax.
        tax = share(order.tax, after, order.items) - share(order.tax, before, order.items)
        rows.append({"name": line.name, "qty": line.qty, "unit": line.unit_price, "net": line.amount, "tax": tax})
        before = after
    number = f"INV-{shop.next_invoice:05d}"
    shop.next_invoice += 1
    invoice = Invoice(number, order.id, rows, order.discount, order.shipping, order.tax, order.total)
    shop.invoices[number] = invoice
    return invoice


def cancel(shop, number):
    if number not in shop.invoices:
        raise ValueError(f"no invoice {number}")
    shop.invoices[number].cancelled = True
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


def test_line_taxes_add_up_to_the_tax_charged():
    shop = Shop()
    order = checkout(shop, {"TEA": 1, "KNIFE": 1})
    invoice = issue(shop, order.id)
    assert [row["tax"] for row in invoice.rows] == [53, 103]
    assert sum(row["tax"] for row in invoice.rows) == order.tax == 156


def test_line_taxes_reflect_the_discount():
    shop = Shop()
    order = checkout(shop, {"PAN": 1, "MUG": 1}, code="SPRING10")
    invoice = issue(shop, order.id)
    assert [row["tax"] for row in invoice.rows] == [260, 74]
    assert sum(row["tax"] for row in invoice.rows) == order.tax == 334
```
