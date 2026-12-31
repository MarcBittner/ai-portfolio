Each refund now records the money for each returned product in `products` (SKU to cents), with shipping kept separately in `shipping`. The product amounts plus shipping always equal `amount`. I also added `refund_slip` in `receipts.py` to display the breakdown. I couldn't run anything here, so I haven't run `pytest`.

Discount and tax are split in proportion to each product's price. The split divides the money actually paid on that refund, so across several partial refunds a product's share can differ by a cent from calculating it on its own.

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
    products: dict  # {sku: cents}
    shipping: int  # cents; products plus shipping make up amount


def check_items(order, items):
    if not items:
        raise ValueError("nothing to return")
    for sku, qty in items.items():
        left = order.line(sku).qty - order.returned.get(sku, 0)
        if qty < 1 or qty > left:
            raise ValueError(f"only {left} of {sku} can still be returned")


def split_by_product(order, items, cents):
    """Divide cents over the returned products by price, adding up to exactly cents."""
    values = {sku: order.line(sku).unit_price * qty for sku, qty in items.items()}
    whole = sum(values.values())
    parts = {}
    running = given = 0
    for sku, value in values.items():
        running += value
        upto = share(cents, running, whole)
        parts[sku] = upto - given
        given = upto
    return parts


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
    goods = due - order.goods_refunded
    order.goods_refunded = due
    shipping = order.shipping if order.fully_returned else 0
    amount = goods + shipping
    products = split_by_product(order, items, goods)
    result = Refund(order_id, request_id, dict(items), amount, products, shipping)
    shop.pay_back(order_id, amount)
    shop.refunds.append(result)
    shop.requests[request_id] = result
    return result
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
    out.append(row("Total", order.total))
    return "\n".join(out)


def refund_slip(order, refund):
    out = [f"Refund for order {order.id}", "-" * WIDTH]
    out += [row(f"{refund.items[sku]} x {order.line(sku).name}", cents) for sku, cents in refund.products.items()]
    if refund.shipping:
        out.append(row("Shipping", refund.shipping))
    out.append("-" * WIDTH)
    out.append(row("Refunded", refund.amount))
    return "\n".join(out)


def returns_slip(order):
    out = [f"Return slip for order {order.id}", "-" * WIDTH]
    for line in order.lines:
        left = line.qty - order.returned.get(line.sku, 0)
        out.append(f"{line.name}: {left} of {line.qty} can still be returned")
    return "\n".join(out)
```
=== tests/test_refunds.py
```python
from shop.orders import checkout
from shop.receipts import refund_slip
from shop.refunds import refund
from shop.store import Shop


def make_order(shop):
    return checkout(shop, {"MUG": 1, "TEA": 1, "CLOTH": 1}, code="SPRING10")


def test_refund_pays_the_order_back():
    shop = Shop()
    order = checkout(shop, {"TEA": 1})
    assert refund(shop, order.id, {"TEA": 1}, "r1").amount == order.total


def test_refund_shows_the_money_for_each_product():
    shop = Shop()
    order = make_order(shop)
    result = refund(shop, order.id, {"MUG": 1, "TEA": 1, "CLOTH": 1}, "r1")
    assert result.products == {"MUG": 973, "TEA": 633, "CLOTH": 404}
    assert result.shipping == 690
    assert sum(result.products.values()) + result.shipping == result.amount == order.total


def test_partial_refunds_break_down_only_what_they_return():
    shop = Shop()
    order = make_order(shop)
    first = refund(shop, order.id, {"MUG": 1}, "r1")
    assert (first.products, first.shipping, first.amount) == ({"MUG": 973}, 0, 973)
    second = refund(shop, order.id, {"TEA": 1, "CLOTH": 1}, "r2")
    assert (second.products, second.shipping, second.amount) == ({"TEA": 633, "CLOTH": 404}, 690, 1727)
    assert first.amount + second.amount == order.total


def test_refund_slip_lists_each_product():
    shop = Shop()
    order = make_order(shop)
    slip = refund_slip(order, refund(shop, order.id, {"MUG": 1}, "r1"))
    assert "1 x Stoneware mug" in slip
    assert "$9.73" in slip
    assert "Shipping" not in slip
```
