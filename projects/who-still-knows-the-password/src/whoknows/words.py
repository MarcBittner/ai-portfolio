"""Dates and times as a reader says them."""
from datetime import datetime


def day(d: datetime) -> str:
    return f"{d:%B} {d.day}"


def clock(d: datetime) -> str:
    return f"{d.hour % 12 or 12}:{d:%M} {'PM' if d.hour >= 12 else 'AM'}"
