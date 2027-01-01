"""Pairs the alarms of the two systems one to one and says what was lost, late or extra."""
from .data import SILENT
from .door import Result
from .systems import Alarm

LATE_AFTER = 60


def pair(old: list[Alarm], new: list[Alarm]) -> tuple[list[tuple[Alarm, Alarm | None]], list[Alarm]]:
    """By account, kind and message number; out of silence by account and the hour it was due.
    Never by time alone. A silent alarm the new system raised in a later hour for the same
    account is the same alarm, late."""
    free: dict[str, list[Alarm]] = {}
    for n in new:
        free.setdefault(n.key, []).append(n)
    found: dict[Alarm, Alarm] = {}
    for o in old:
        if free.get(o.key):
            found[o] = free[o.key].pop(0)
    rest = sorted((n for group in free.values() for n in group), key=lambda a: a.opened)
    for o in old:
        if o not in found and o.code == SILENT:
            for n in rest:
                if n.code == SILENT and n.account == o.account and n.opened >= o.opened - LATE_AFTER:
                    found[o] = n
                    rest.remove(n)
                    break
    return [(o, found.get(o)) for o in old], rest


def compare(result: Result) -> dict:
    since = result.start
    old = [a for a in result.old.alarms if a.opened >= since]
    new = [a for a in result.new.alarms if a.opened >= since]
    pairs, extra = pair(old, new)
    both = [(o, n) for o, n in pairs if n]
    return {
        "lost": [o for o, n in pairs if not n] + result.orphaned,
        "late": [(o, n) for o, n in both if n.opened - o.opened > LATE_AFTER],
        "extra": extra,
        "both": [(o, n) for o, n in both if n.opened - o.opened <= LATE_AFTER],
    }


def way_back(result: Result) -> dict:
    """After a turn: which alarms nobody rang, which rang twice, and which rang late."""
    rang: dict[Alarm, list[int]] = {}
    for r in result.rings:
        rang.setdefault(r.alarm, []).append(r.at)
    pairs, extra = pair(result.old.alarms, result.new.alarms)
    left, twice, late = [], [], []
    for o, n in pairs:
        times = sorted(rang.get(o, []) + rang.get(n, []))
        if not times:
            left.append(o)
            continue
        if len(times) > 1:
            twice.append((o, times))
        if times[0] - o.opened > LATE_AFTER:
            late.append((o, times))
    return {"left": left, "twice": twice, "late": late, "extra_calls": [n for n in extra if n in rang]}
