"""Business-day deadlines for borrower letters, as read from 12 CFR 1024.35, 1024.36 and 1024.41."""
from datetime import date, timedelta
from functools import lru_cache

ACK = "Acknowledge in writing"
CLOCKS = {
    "error": [(ACK, 5, "1024.35(d)"), ("Correct it or answer", 30, "1024.35(e)(3)")],
    "payoff": [(ACK, 5, "1024.35(d)"), ("Correct it or answer (payoff figure)", 7, "1024.35(e)(3)")],
    "info": [(ACK, 5, "1024.36(c)"), ("Send the information", 30, "1024.36(d)(2)")],
    "owner": [(ACK, 5, "1024.36(c)"), ("Say who owns the loan", 10, "1024.36(d)(2)")],
    "hardship": [("Acknowledge the application for help", 5, "1024.41(b)(2)")],
}


def _nth(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


@lru_cache(maxsize=64)
def holidays(year: int) -> frozenset[date]:
    fixed = [date(year, 1, 1), date(year, 6, 19), date(year, 7, 4), date(year, 11, 11), date(year, 12, 25),
             date(year + 1, 1, 1)]
    last_may = date(year, 5, 31)
    out = {_nth(year, 1, 0, 3), _nth(year, 2, 0, 3), last_may - timedelta(days=last_may.weekday()),
           _nth(year, 9, 0, 1), _nth(year, 10, 0, 2), _nth(year, 11, 3, 4)}
    for d in fixed:
        out.add(d - timedelta(days=1) if d.weekday() == 5 else d + timedelta(days=1) if d.weekday() == 6 else d)
    return frozenset(out)


def add_business_days(start: date, n: int) -> date:
    d = start
    while n:
        d += timedelta(days=1)
        if d.weekday() < 5 and d not in holidays(d.year):
            n -= 1
    return d


def deadlines(clock: str, received: str) -> list[dict]:
    start = date.fromisoformat(received)
    return [{"what": what, "days": n, "rule": rule, "due": add_business_days(start, n).isoformat()}
            for what, n, rule in CLOCKS.get(clock, [])]
