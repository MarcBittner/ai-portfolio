"""When may an automatic severity grader replace a second human read?

Only severe cases count: a grader that calls a severe finding harmless is the failure that reaches a report.
The bar is met when the exact one-sided 95% upper bound on the miss rate is at or under it.
"""
import csv
import io
import math
from functools import lru_cache

ALPHA = 0.05
MOST_CASES = 5000


def tail(misses: int, n: int, rate: float) -> float:
    """Chance of seeing at most `misses` in n cases if the true miss rate were `rate`."""
    if misses >= n:
        return 1.0
    lp, lq = math.log(rate), math.log1p(-rate)
    lg = math.lgamma
    return math.fsum(math.exp(lg(n + 1) - lg(i + 1) - lg(n - i + 1) + i * lp + (n - i) * lq) for i in range(misses + 1))


def upper_bound(checked: int, missed: int) -> float:
    if missed >= checked:
        return 1.0
    lo, hi = missed / checked, 1.0
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if tail(missed, checked, mid) > ALPHA else (lo, mid)
    return hi


def cases_for(misses: int, bar: float) -> int:
    """Fewest severe cases that clear the bar with this many misses."""
    lo, hi = misses, MOST_CASES + 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if tail(misses, mid, bar) <= ALPHA else (mid, hi)
    return hi


@lru_cache(maxsize=512)
def extra_cases(checked: int, missed: int, bar: float) -> int | None:
    """Severe cases still to double-read if misses go on at the seen rate. None: no amount will do."""
    if checked and missed / checked >= bar:
        return None
    allowed = missed
    while True:
        total = max(checked, cases_for(allowed, bar))
        if total > MOST_CASES:
            return None
        # Integer ceiling: a float product can land a hair above a whole number.
        expected = -(-missed * total // checked) if checked else 0
        if expected <= allowed:
            return total - checked
        allowed += 1


def read_csv(text: str, severe_from: int) -> dict:
    rows = csv.DictReader(io.StringIO(text.strip().lstrip("\ufeff")))
    names = [(n or "").strip().lower() for n in rows.fieldnames or []]
    if not {"transcript", "expert", "grader"} <= set(names):
        raise ValueError("The file needs the columns transcript, expert and grader")
    rows.fieldnames = names
    seen: set[str] = set()
    missed, severe, alarms = [], 0, 0
    try:
        for row in rows:
            at, ident = f"line {rows.line_num}", (row["transcript"] or "").strip()
            scores = [(row[k] or "").strip() for k in ("expert", "grader")]
            if not ident or any(s not in ("0", "1", "2", "3", "4") for s in scores):
                raise ValueError(f"{at}: give a transcript name and two whole severities from 0 to 4")
            if ident in seen:
                raise ValueError(f"{at}: transcript {ident[:40]} is in the file twice and may count only once")
            seen.add(ident)
            expert, grader = (int(s) >= severe_from for s in scores)
            severe += expert
            alarms += grader and not expert
            if expert and not grader:
                missed.append(ident)
    except csv.Error as e:
        raise ValueError(f"The file cannot be read as CSV: {e}") from e
    if not severe:
        raise ValueError("The file has no severe case, so it says nothing about missed ones")
    if severe > MOST_CASES:
        raise ValueError(f"At most {MOST_CASES} severe cases can be counted")
    return {"read": len(seen), "severe_checked": severe, "missed": len(missed), "false_alarms": alarms,
            "missed_ids": missed[:50]}
