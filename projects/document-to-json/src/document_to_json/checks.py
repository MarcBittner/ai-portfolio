"""Arithmetic a document must pass before its numbers are trusted."""

from dataclasses import dataclass
from decimal import Decimal

CENT = Decimal("0.01")


@dataclass
class Check:
    name: str
    passed: bool
    detail: str


def equal(name: str, expected: Decimal | None, found: Decimal | None, tolerance: Decimal = CENT) -> Check:
    if expected is None or found is None:
        return Check(name, False, "cannot run: a number is missing")
    passed = abs(expected - found) <= tolerance
    return Check(name, passed, f"expected {expected:.2f}, document says {found:.2f}")


def total_of(amounts: list[Decimal]) -> Decimal | None:
    return sum(amounts, Decimal("0")) if amounts else None


def add(*amounts: Decimal | None) -> Decimal | None:
    return None if None in amounts else sum(amounts, Decimal("0"))
