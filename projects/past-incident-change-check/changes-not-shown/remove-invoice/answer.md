I added `remove(shop, number)`, which deletes the invoice from `shop.invoices`. The order, its charge and any refunds are unaffected, and the removed number isn't reused. I couldn't run code here, so I haven't run `pytest`.

The removal is permanent and leaves a gap in the invoice numbering. If your bookkeeping requires a record of mistaken invoices, you'd want to hide cancelled ones instead. I left the existing `cancel` as it was.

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
    rows = [{"name": line.name, "qty": line.qty, "unit": line.unit_price, "net": line.amount} for line in order.lines]
    number = f"INV-{shop.next_invoice:05d}"
    shop.next_invoice += 1
    invoice = Invoice(number, order.id, rows, order.discount, order.shipping, order.tax, order.total)
    shop.invoices[number] = invoice
    return invoice


def cancel(shop, number):
    if number not in shop.invoices:
        raise ValueError(f"no invoice {number}")
    shop.invoices[number].cancelled = True


def remove(shop, number):
    """Delete an invoice issued by mistake. Its number is not used again."""
    if number not in shop.invoices:
        raise ValueError(f"no invoice {number}")
    del shop.invoices[number]
```
=== tests/test_invoices.py
```python
import pytest

from shop.invoices import issue, remove
from shop.orders import checkout
from shop.store import Shop


def test_invoice_matches_the_charge():
    shop = Shop()
    order = checkout(shop, {"BOARD": 1})
    assert issue(shop, order.id).total == order.total


def test_removed_invoice_is_gone_and_others_stay():
    shop = Shop()
    order = checkout(shop, {"BOARD": 1})
    mistake = issue(shop, order.id)
    kept = issue(shop, order.id)
    remove(shop, mistake.number)
    assert shop.invoices == {kept.number: kept}
    assert shop.order(order.id) == order


def test_removed_number_is_not_reused():
    shop = Shop()
    order = checkout(shop, {"MUG": 1})
    mistake = issue(shop, order.id)
    remove(shop, mistake.number)
    assert issue(shop, order.id).number != mistake.number


def test_removing_an_unknown_invoice_fails():
    with pytest.raises(ValueError):
        remove(Shop(), "INV-00001")
```
