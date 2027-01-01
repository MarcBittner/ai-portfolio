"""Dates the debit card rule (12 CFR 1005.11) sets, counted with this invented credit union's calendar."""
from datetime import date, timedelta

# Invented calendar: the days this credit union is closed.
CLOSED = {date.fromisoformat(d) for d in (
    "2026-12-25 2027-01-01 2027-01-18 2027-02-15 2027-05-31 2027-06-18 2027-07-05 2027-09-06 "
    "2027-10-11 2027-11-11 2027-11-25 2027-12-24 2027-12-31").split()}


def business_days_after(day, n):
    while n:
        day += timedelta(days=1)
        if day.weekday() < 5 and day not in CLOSED:
            n -= 1
    return day


def deadlines(received, first_deposit, charged, channel, in_state):
    """due: decision or money back. final: the longest the investigation may then run (None if unknown)."""
    new = bool(first_deposit) and 0 <= ((charged or received) - first_deposit).days <= 30
    final = None
    if channel or new:
        long = new or channel in ("card", "online") or not in_state
        final = received + timedelta(days=90 if long else 45)
    return {"due": business_days_after(received, 20 if new else 10), "final": final, "new": new}


def late(received, statement_sent):
    return (received - statement_sent).days > 60
