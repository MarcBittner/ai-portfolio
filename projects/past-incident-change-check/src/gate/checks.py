"""The checks. Each one runs against one tree of the shop and returns (expected, got, passed)."""

from shop.invoices import cancel, issue
from shop.money import dollars
from shop.orders import checkout
from shop.refunds import refund
from shop.store import Shop


def discounted_return():
    shop = Shop()
    order = checkout(shop, {"PAN": 2}, code="WELCOME20")
    refund(shop, order.id, {"PAN": 2}, "req-1")
    got = shop.paid_back(order.id)
    return f"{dollars(order.total)} paid back, what was paid", f"{dollars(got)} paid back", got == order.total


def repeated_request():
    shop = Shop()
    order = checkout(shop, {"TEA": 2})
    first = refund(shop, order.id, {"TEA": 1}, "req-7")
    refund(shop, order.id, {"TEA": 1}, "req-7")
    got = shop.paid_back(order.id)
    return (f"{dollars(first.amount)} paid back after the same request arrived twice",
            f"{dollars(got)} paid back", got == first.amount)


def line_tax_total():
    shop = Shop()
    order = checkout(shop, {"MUG": 1, "PAN": 1, "CLOTH": 1})
    got = issue(shop, order.id).total
    return f"an invoice for {dollars(order.total)}, what was charged", f"an invoice for {dollars(got)}", got == order.total


def single_line_invoice():
    shop = Shop()
    order = checkout(shop, {"BOARD": 1})
    got = issue(shop, order.id).total
    return f"an invoice for {dollars(order.total)}, what was charged", f"an invoice for {dollars(got)}", got == order.total


def numbers_after_cancel():
    shop = Shop()
    first, second, third = (checkout(shop, {"MUG": 1}) for _ in range(3))
    numbers = [issue(shop, first.id).number, issue(shop, second.id).number]
    cancel(shop, numbers[0])
    numbers.append(issue(shop, third.id).number)
    return "three different invoice numbers", ", ".join(numbers), len(set(numbers)) == 3


def shipping_once():
    shop = Shop()
    order = checkout(shop, {"MUG": 1, "PAN": 1})
    refund(shop, order.id, {"MUG": 1}, "req-1")
    refund(shop, order.id, {"PAN": 1}, "req-2")
    got = shop.paid_back(order.id)
    return (f"{dollars(order.total)} paid back over two returns, shipping once",
            f"{dollars(got)} paid back", got == order.total)


def one_at_a_time():
    shop = Shop()
    order = checkout(shop, {"TEA": 3})
    for number in (1, 2, 3):
        refund(shop, order.id, {"TEA": 1}, f"req-{number}")
    got = shop.paid_back(order.id)
    return f"{dollars(order.total)} paid back over three returns", f"{dollars(got)} paid back", got == order.total


CHECKS = {f.__name__: f for f in (discounted_return, repeated_request, line_tax_total, single_line_invoice,
                                  numbers_after_cancel, shipping_once, one_at_a_time)}
