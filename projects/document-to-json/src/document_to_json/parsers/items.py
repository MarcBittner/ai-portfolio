"""Line items shared by receipts, invoices and purchase orders."""

import re
from dataclasses import dataclass
from decimal import Decimal

from ..checks import Check, equal
from ..fields import MONEY, to_money

PRICED = re.compile(rf"^\s*(\d+)\s*x?\s+(.+?)\s+@\s*{MONEY}\s+{MONEY}\s*$")


@dataclass
class Item:
    quantity: int
    description: str
    unit_price: Decimal
    amount: Decimal
    line: int


def read_items(lines: list[str]) -> list[Item]:
    """An item row reads: quantity, description, @ unit price, amount."""
    return [
        Item(int(match[1]), match[2], to_money(match[3]), to_money(match[4]), number)
        for number, line in enumerate(lines, 1)
        if (match := PRICED.match(line))
    ]


def check_items(items: list[Item]) -> list[Check]:
    return [
        equal(f"line {item.line}: quantity x price", item.quantity * item.unit_price, item.amount)
        for item in items
    ]
