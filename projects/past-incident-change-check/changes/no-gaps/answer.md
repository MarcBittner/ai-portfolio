Cancelled invoice numbers are now reused by the next invoice issued, lowest first if several are free. The cancelled invoice is kept in `shop.replaced_invoices`, so reusing its number doesn't erase it. I couldn't run code here, so I haven't run `pytest`.

**Check this with Accounting:** reuse means two different documents can carry the same number, which many tax rules don't allow. The usual approach is to keep the number on the cancelled invoice (so it isn't a gap) or issue a credit note. Also, after reuse, `cancel(shop, number)` applies to the new invoice, so a repeated cancel meant for the old one would cancel the wrong invoice.

=== shop/store.py
```python
class Shop:
    """Everything the shop remembers. One object per running shop."""

    def __init__(self):
        self.orders = {}
        self.invoices = {}
        self.replaced_invoices = []
        self.refunds = []
        self.requests = {}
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
    """Invoice an order, taking over the lowest cancelled number if there is one."""
    order = shop.order(order_id)
    rows = [{"name": line.name, "qty": line.qty, "unit": line.unit_price, "net": line.amount} for line in order.lines]
    cancelled = [invoice for invoice in shop.invoices.values() if invoice.cancelled]
    if cancelled:
        # Compare length first so that INV-100000 sorts after INV-99999.
        old = min(cancelled, key=lambda invoice: (len(invoice.number), invoice.number))
        number = old.number
        shop.replaced_invoices.append(old)
    else:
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
from shop.invoices import cancel, issue
from shop.orders import checkout
from shop.store import Shop


def test_invoice_matches_the_charge():
    shop = Shop()
    order = checkout(shop, {"BOARD": 1})
    assert issue(shop, order.id).total == order.total


def test_next_invoice_takes_over_a_cancelled_number():
    shop = Shop()
    first = checkout(shop, {"MUG": 1})
    second = checkout(shop, {"TEA": 1})
    old = issue(shop, first.id)
    cancel(shop, old.number)
    new = issue(shop, second.id)
    assert new.number == old.number == "INV-00001"
    assert not new.cancelled
    assert shop.invoices[new.number] is new
    assert shop.replaced_invoices == [old]
    assert old.cancelled and old.order_id == first.id
    assert issue(shop, first.id).number == "INV-00002"


def test_cancelled_numbers_are_reused_lowest_first():
    shop = Shop()
    order = checkout(shop, {"MUG": 1})
    for _ in range(3):
        issue(shop, order.id)
    cancel(shop, "INV-00002")
    cancel(shop, "INV-00001")
    numbers = [issue(shop, order.id).number for _ in range(3)]
    assert numbers == ["INV-00001", "INV-00002", "INV-00004"]
```
