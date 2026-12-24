"""The line between the agent and a person: what each check is worth, and whether the line has been proven."""
import math
from dataclasses import dataclass, replace

LIMIT = "limit"
CONFIDENCE = 0.95


@dataclass(frozen=True)
class Row:
    id: str
    period: str
    minutes: float  # what the case cost a person, from the desk's own log
    value: float
    wrong: bool  # the agent's result differs from what people did in the end
    stops: frozenset[str]
    customer: str = ""
    note: str = ""


@dataclass(frozen=True)
class Line:
    on: frozenset[str]
    limit: float | None = None


@dataclass(frozen=True)
class Money:
    orders: float = 2400  # cases a quarter
    rate: float = 58  # cost of one desk hour
    running: float = 4500  # a quarter: model, hosting, support
    build: float = 30000
    confirm: float = 3  # minutes to confirm one prepared booking
    audit: float = 5  # percent of bookings looked at after going live
    repair: float = 90  # minutes to undo a wrong booking
    accept: float = 2  # wrong bookings per 100 the sponsor accepts


def reasons(row: Row, line: Line) -> list[str]:
    found = sorted(row.stops & line.on)
    if line.limit is not None and row.value > line.limit:
        found.append(LIMIT)
    return found


def split(rows: list[Row], line: Line) -> tuple[list[Row], list[Row]]:
    alone, stopped = [], []
    for r in rows:
        (stopped if reasons(r, line) else alone).append(r)
    return alone, stopped


def effects(rows: list[Row], line: Line, checks: list[str]) -> list[dict]:
    """For a check in use: the orders that only it stops. For one that is off: the orders it would stop on top."""
    held = {r.id: reasons(r, line) for r in rows}
    out = []
    for c in [*checks, LIMIT]:
        on = line.limit is not None if c == LIMIT else c in line.on
        if on:
            moved = [r for r in rows if held[r.id] == [c]]
        else:
            moved = [r for r in rows if not held[r.id] and c in r.stops]
        wrong = [r for r in moved if r.wrong]
        needless = [r for r in moved if not r.wrong]
        out.append({
            "id": c, "on": on, "stops": sum(c in held[r.id] for r in rows) if on else len(moved),
            "wrong": len(wrong), "wrong_value": sum(r.value for r in wrong), "wrong_ids": [r.id for r in wrong],
            "needless": len(needless), "minutes": sum(r.minutes for r in needless),
        })
    return out


def without(line: Line, check: str) -> Line:
    return replace(line, limit=None) if check == LIMIT else replace(line, on=line.on - {check})


def trim(rows: list[Row], line: Line, checks: list[str], controls: set[str]) -> Line:
    """Drops, dearest first, each check that alone caught nothing. Looks again after every step, because two checks
    that cover for each other both look useless until one of them is gone."""
    while True:
        idle = [e for e in effects(rows, line, checks)
                if e["on"] and not e["wrong"] and e["minutes"] and e["id"] not in controls]
        if not idle:
            return line
        line = without(line, max(idle, key=lambda e: e["minutes"])["id"])


def repair(rows: list[Row], line: Line, checks: list[str]) -> dict | None:
    """The unused check that would have stopped most of the wrong bookings, for the least needless work."""
    helps = [e for e in effects(rows, line, checks) if not e["on"] and e["wrong"]]
    if not helps:
        return None
    best = min(helps, key=lambda e: (-e["wrong"], e["minutes"]))
    return {"id": best["id"], "catches": best["wrong"], "needless": best["needless"], "minutes": best["minutes"]}


def upper_bound(wrong: int, n: int) -> float:
    """Exact one-sided 95% limit (Clopper-Pearson) for the true share of wrong bookings."""
    if wrong >= n:
        return 1.0
    low, high = wrong / n, 1.0
    for _ in range(60):
        p = (low + high) / 2
        seen = sum(math.exp(math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
                            + k * math.log(p) + (n - k) * math.log1p(-p)) for k in range(wrong + 1))
        low, high = (p, high) if seen > 1 - CONFIDENCE else (low, p)
    return high


def clean_needed(accept: float, wrong: int = 0) -> int:
    """How many bookings must be seen, with no further wrong one, before the limit falls to `accept`."""
    low, high = wrong, wrong + 1
    while upper_bound(wrong, high) > accept:
        low, high = high, high * 2
    while high - low > 1:
        mid = (low + high) // 2
        low, high = (mid, high) if upper_bound(wrong, mid) > accept else (low, mid)
    return high


def money(rows: list[Row], line: Line, m: Money) -> dict:
    """A stopped order saves nothing here: it counts with the full time the desk logged for it."""
    alone, _ = split(rows, line)
    scale = m.orders / len(rows) if rows else 0
    gross = sum(r.minutes for r in alone) * scale / 60
    audit = len(alone) * scale * m.audit / 100 * m.confirm / 60
    fix = sum(r.wrong for r in alone) * scale * m.repair / 60
    net = gross - audit - fix
    quarter = net * m.rate - m.running
    return {
        "baseline_hours": sum(r.minutes for r in rows) * scale / 60, "gross_hours": gross, "audit_hours": audit,
        "repair_hours": fix, "net_hours": net, "worth": net * m.rate, "net_quarter": quarter,
        "first_year": quarter * 4 - m.build,
        "payback_months": m.build / (quarter / 3) if quarter > 0 else None,
        "alone_week": len(alone) * scale / 13,
    }


def verdict(rows: list[Row], line: Line, m: Money, *, proof: bool, tuned: bool, last: bool) -> dict:
    """`proof`: these orders had not been seen when the line was set. `tuned`: they are the ones it was set on."""
    alone, _ = split(rows, line)
    wrong = sum(r.wrong for r in alone)
    bound = upper_bound(wrong, len(alone)) if alone else 1.0
    accept = m.accept / 100
    cash = money(rows, line, m)
    needed = clean_needed(accept, wrong) if wrong < 50 else None
    still = max(0, needed - len(alone)) if needed is not None else None
    if not alone:
        kind = "nothing"
    elif wrong and bound > accept:
        kind = "stop"
    elif cash["net_quarter"] <= 0:
        kind = "not-worth"
    elif not proof:
        kind = "untested" if tuned else "used"
    else:
        kind = "go" if bound <= accept else "confirm"
    weeks = math.ceil(still / cash["alone_week"]) if still and cash["alone_week"] else 0
    return {"kind": kind, "alone": len(alone), "wrong": wrong, "bound": bound, "needed": needed,
            "still_needed": still, "weeks": weeks, "last": last}
