`issue` now takes the year, and each year has its own counter starting at 1. I couldn't run anything here, so I haven't confirmed that `pytest` passes.

```python
=== shop/invoices.py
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


def issue(shop, order_id, year):
    order = shop.order(order_id)
    rows = [{"name": line.name, "qty": line.qty, "unit": line.unit_price, "net": line.amount} for line in order.lines]
    sequence = shop.next_invoice.get(year, 1)
    number = f"INV-{year}-{sequence:05d}"
    shop.next_invoice[year] = sequence + 1
    invoice = Invoice(number, order.id, rows, order.discount, order.shipping, order.tax, order.total)
    shop.invoices[number] = invoice
    return invoice


def cancel(shop, number):
    if number not in shop.invoices:
        raise ValueError(f"no invoice {number}")
    shop.invoices[number].cancelled = True
=== shop/store.py
class Shop:
    """Everything the shop remembers. One object per running shop."""

    def __init__(self):
        self.orders = {}
        self.invoices = {}
        self.refunds = []
        self.requests = {}
        self.next_order = 1
        self.next_invoice = {}  # year -> next sequence number
        self.payouts = []

    def order(self, order_id):
        if order_id not in self.orders:
            raise ValueError(f"no order {order_id}")
        return self.orders[order_id]

    def pay_back(self, order_id, cents):
        self.payouts.append((order_id, cents))

    def paid_back(self, order_id):
        return sum(cents for oid, cents in self.payouts if oid == order_id)
=== tests/test_invoices.py
from shop.invoices import issue
from shop.orders import checkout
from shop.store import Shop


def test_invoice_matches_the_charge():
    shop = Shop()
    order = checkout(shop, {"BOARD": 1})
    assert issue(shop, order.id, 2027).total == order.total


def test_invoice_numbers_start_again_each_year():
    shop = Shop()
    order = checkout(shop, {"MUG": 1})
    assert issue(shop, order.id, 2026).number == "INV-2026-00001"
    assert issue(shop, order.id, 2026).number == "INV-2026-00002"
    assert issue(shop, order.id, 2027).number == "INV-2027-00001"


def test_earlier_year_continues_its_own_numbering():
    shop = Shop()
    order = checkout(shop, {"MUG": 1})
    issue(shop, order.id, 2026)
    issue(shop, order.id, 2027)
    assert issue(shop, order.id, 2026).number == "INV-2026-00002"
    assert set(shop.invoices) == {"INV-2026-00001", "INV-2026-00002", "INV-2027-00001"}
```
