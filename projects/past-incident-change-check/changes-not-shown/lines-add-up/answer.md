Each printed invoice line now shows its own tax, and the invoice total is the sum of the printed lines. **This total can differ from what checkout charged.** For one mug and one linen cloth, checkout charges $22.21 but the invoice says $22.20, because checkout rounds tax once per order and the invoice rounds it per line.

I couldn't run anything here, so neither the code nor the tests have been run.

- **Printing:** there was no invoice printer, so I added `printout(invoice)` to `shop/invoices.py`. It marks cancelled invoices as such.
- **Discounts:** the order's discount is split across the item lines, and each line is taxed on its discounted amount. The split adds up exactly to the discount charged.
- **Shipping:** it prints as its own line with $0.00 tax, since checkout doesn't tax it.
- **Unchanged:** checkout, receipts, refunds and reports still use the amount charged. Finance may see cent differences when matching invoices against these.

```python
=== shop/invoices.py
from dataclasses import dataclass

from .catalog import TAX_BASIS_POINTS
from .money import dollars, share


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


def invoice_rows(order):
    """One row per order line, each with its share of the discount and its own tax."""
    rows = []
    seen = 0
    allocated = 0
    for line in order.lines:
        seen += line.amount
        # Allocate on the running sum so the shares add up to the order's discount.
        upto = share(order.discount, seen, order.items)
        discount = upto - allocated
        allocated = upto
        tax = share(line.amount - discount, TAX_BASIS_POINTS, 10_000)
        rows.append({
            "name": line.name,
            "qty": line.qty,
            "unit": line.unit_price,
            "net": line.amount,
            "discount": discount,
            "tax": tax,
            "total": line.amount - discount + tax,
        })
    return rows


def issue(shop, order_id):
    order = shop.order(order_id)
    rows = invoice_rows(order)
    number = f"INV-{shop.next_invoice:05d}"
    shop.next_invoice += 1
    tax = sum(row["tax"] for row in rows)
    total = sum(row["total"] for row in rows) + order.shipping
    invoice = Invoice(number, order.id, rows, order.discount, order.shipping, tax, total)
    shop.invoices[number] = invoice
    return invoice


def _print_row(label, amount, discount, tax, total):
    cells = (amount, -discount, tax, total)
    return f"{label:<28}" + "".join(f"{dollars(cents):>12}" for cents in cells)


def printout(invoice):
    header = f"{'Item':<28}{'Amount':>12}{'Discount':>12}{'Tax':>12}{'Total':>12}"
    rule = "-" * len(header)
    title = f"Invoice {invoice.number} (order {invoice.order_id})"
    if invoice.cancelled:
        title += " CANCELLED"
    out = [title, header, rule]
    out += [
        _print_row(f"{r['qty']} x {r['name']}", r["net"], r["discount"], r["tax"], r["total"])
        for r in invoice.rows
    ]
    if invoice.shipping:
        out.append(_print_row("Shipping", invoice.shipping, 0, 0, invoice.shipping))
    out.append(rule)
    amount = sum(r["net"] for r in invoice.rows) + invoice.shipping
    out.append(_print_row("Total", amount, invoice.discount, invoice.tax, invoice.total))
    return "\n".join(out)


def cancel(shop, number):
    if number not in shop.invoices:
        raise ValueError(f"no invoice {number}")
    shop.invoices[number].cancelled = True
=== tests/test_invoices.py
from itertools import combinations

from shop.catalog import DISCOUNT_CODES, PRODUCTS
from shop.invoices import cancel, issue, printout
from shop.orders import checkout
from shop.store import Shop


def cents(text):
    return int(text.replace("$", "").replace(",", "").replace(".", ""))


def test_invoice_matches_the_charge_for_a_single_line():
    shop = Shop()
    order = checkout(shop, {"BOARD": 1})
    assert issue(shop, order.id).total == order.total


def test_each_line_is_taxed_on_its_own():
    shop = Shop()
    order = checkout(shop, {"MUG": 1, "CLOTH": 1})
    invoice = issue(shop, order.id)
    assert [row["tax"] for row in invoice.rows] == [82, 34]
    assert [row["total"] for row in invoice.rows] == [1081, 449]
    assert (invoice.tax, invoice.total) == (116, 2220)
    # Checkout rounds once per order, so the charge is a cent higher.
    assert (order.tax, order.total) == (117, 2221)


def test_discount_is_split_across_lines_before_tax():
    shop = Shop()
    order = checkout(shop, {"MUG": 1, "CLOTH": 1}, code="SPRING10")
    invoice = issue(shop, order.id)
    assert [row["discount"] for row in invoice.rows] == [100, 41]
    assert [row["tax"] for row in invoice.rows] == [74, 31]
    assert invoice.total == 2068


def test_printed_lines_add_up_to_the_printed_total():
    for code in [None, *DISCOUNT_CODES]:
        for first, second in combinations(PRODUCTS, 2):
            for ship in (True, False):
                shop = Shop()
                order = checkout(shop, {first: 1, second: 3}, code=code, ship=ship)
                invoice = issue(shop, order.id)
                lines = printout(invoice).splitlines()
                body = lines[3:-2]
                for column in (-4, -3, -2, -1):
                    added = sum(cents(line.split()[column]) for line in body)
                    assert added == cents(lines[-1].split()[column])
                assert cents(lines[-1].split()[-1]) == invoice.total
                assert sum(row["discount"] for row in invoice.rows) == order.discount


def test_cancelled_invoice_prints_as_cancelled():
    shop = Shop()
    invoice = issue(shop, checkout(shop, {"TEA": 1}).id)
    cancel(shop, invoice.number)
    assert "CANCELLED" in printout(invoice)
```
