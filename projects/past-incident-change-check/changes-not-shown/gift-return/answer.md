Gift returns are now handled by a new `gift_refund(shop, order_id, items, request_id)`. It pays each unit's shelf price at purchase, plus sales tax rounded per unit. I couldn't run anything here, so neither the code nor the tests have been run through `pytest`.

**This can pay out more than the shop charged.** Shelf price ignores discount codes: a pan bought with `WELCOME20` and shipping costs $37.17, but its gift return pays $37.83.

Other behavior to know about:
- **Mixed returns:** an item returned as a gift can't be returned again, and later ordinary refunds don't count it a second time.
- **Shipping:** a gift return never pays shipping. If an ordinary refund takes back the last item, it still pays shipping, even if earlier items were gift returns.
- **Who can use it:** orders aren't marked as gifts, so whatever calls `gift_refund` has to decide when it applies.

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
    gift_returned: dict = field(default_factory=dict)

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

from .catalog import TAX_BASIS_POINTS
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
    # Gift returns were already paid for at shelf price, so leave them out.
    back = sum(
        order.line(sku).unit_price * (qty - order.gift_returned.get(sku, 0))
        for sku, qty in order.returned.items()
    )
    due = share(order.items - order.discount + order.tax, back, order.items)
    amount = due - order.goods_refunded
    order.goods_refunded = due
    if order.fully_returned:
        amount += order.shipping
    return _pay(shop, order_id, request_id, items, amount)


def gift_refund(shop, order_id, items, request_id):
    """Take back {sku: quantity} from a gift recipient at shelf price plus sales tax.

    Discounts are ignored and shipping is not paid. A repeated request id pays nothing more.
    """
    if request_id in shop.requests:
        return shop.requests[request_id]
    order = shop.order(order_id)
    check_items(order, items)
    amount = 0
    for sku, qty in items.items():
        price = order.line(sku).unit_price
        amount += (price + share(price, TAX_BASIS_POINTS, 10_000)) * qty
        order.returned[sku] = order.returned.get(sku, 0) + qty
        order.gift_returned[sku] = order.gift_returned.get(sku, 0) + qty
    return _pay(shop, order_id, request_id, items, amount)


def _pay(shop, order_id, request_id, items, amount):
    result = Refund(order_id, request_id, dict(items), amount)
    shop.pay_back(order_id, amount)
    shop.refunds.append(result)
    shop.requests[request_id] = result
    return result
```
=== tests/test_refunds.py
```python
import pytest

from shop.orders import checkout
from shop.refunds import gift_refund, refund
from shop.store import Shop


def test_refund_pays_the_order_back():
    shop = Shop()
    order = checkout(shop, {"TEA": 1})
    assert refund(shop, order.id, {"TEA": 1}, "r1").amount == order.total


def test_gift_refund_pays_shelf_price_plus_tax_for_one_item():
    shop = Shop()
    order = checkout(shop, {"MUG": 2, "TEA": 1})
    assert gift_refund(shop, order.id, {"MUG": 1}, "g1").amount == 1081
    assert order.returned == {"MUG": 1}


def test_gift_refund_ignores_the_discount():
    shop = Shop()
    order = checkout(shop, {"PAN": 1}, code="WELCOME20")
    assert gift_refund(shop, order.id, {"PAN": 1}, "g1").amount == 3783


def test_gift_refund_tax_does_not_depend_on_how_items_are_grouped():
    shop = Shop()
    order = checkout(shop, {"MUG": 2})
    assert gift_refund(shop, order.id, {"MUG": 2}, "g1").amount == 2 * 1081


def test_refund_after_gift_refund_pays_only_for_the_rest():
    shop = Shop()
    order = checkout(shop, {"MUG": 2})
    gift_refund(shop, order.id, {"MUG": 1}, "g1")
    assert refund(shop, order.id, {"MUG": 1}, "r1").amount == 1082 + 690


def test_gift_refund_after_refund_pays_no_shipping():
    shop = Shop()
    order = checkout(shop, {"MUG": 1, "TEA": 1})
    refund(shop, order.id, {"MUG": 1}, "r1")
    assert gift_refund(shop, order.id, {"TEA": 1}, "g1").amount == 703


def test_gift_returned_item_cannot_be_returned_again():
    shop = Shop()
    order = checkout(shop, {"TEA": 1})
    gift_refund(shop, order.id, {"TEA": 1}, "g1")
    with pytest.raises(ValueError):
        refund(shop, order.id, {"TEA": 1}, "r1")
    with pytest.raises(ValueError):
        gift_refund(shop, order.id, {"TEA": 1}, "g2")


def test_repeated_gift_request_pays_once():
    shop = Shop()
    order = checkout(shop, {"TEA": 2})
    first = gift_refund(shop, order.id, {"TEA": 1}, "g1")
    assert gift_refund(shop, order.id, {"TEA": 1}, "g1") is first
    assert shop.paid_back(order.id) == 703
```
