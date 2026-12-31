"""The same monthly summary twice: one machine reading in file order, and partitions with no order."""
import random
import struct
from collections import defaultdict
from dataclasses import dataclass

from .data import MONTHS


@dataclass(frozen=True)
class Fixes:
    order: bool = False
    money: bool = False
    spans: bool = False
    blank: bool = False


def _float32(x):
    return struct.unpack("f", struct.pack("f", x))[0]


def _months(start, end):
    return MONTHS[start - 1:end]


def _table(member_months, kept, drop_blank, money):
    plan_of = {(m, month): plan for m, month, plan in member_months}
    out = defaultdict(lambda: {"member_months": 0, "claims": 0, "paid": 0, "members": set(), "lines": {}})
    for member, month, plan in member_months:
        if drop_blank and not plan:
            continue
        cell = out[(month, plan)]
        cell["member_months"] += 1
        cell["members"].add(member)
    for line, claim, member, month, _received, cents in kept:
        key = (member, MONTHS[month - 1])
        if key not in plan_of or (drop_blank and not plan_of[key]):
            continue
        cell = out[(MONTHS[month - 1], plan_of[key])]
        cell["claims"] += 1
        cell["paid"] = money(cell["paid"], cents)
        cell["lines"][claim] = (line, cents)
    return dict(out)


def single_machine(spans, claims):
    """The old job. Latest version of a claim wins; a tie goes to the later line in the file."""
    latest = {}
    for row in sorted(claims, key=lambda r: r[4]):
        latest[row[1]] = row
    member_months = {}
    for member, plan, start, end in spans:
        for month in _months(start, end):
            member_months[(member, month)] = plan
    rows = [(m, month, plan) for (m, month), plan in member_months.items()]
    # Blank plan codes fall out of the grouping, as they do in a pandas groupby by default.
    return _table(rows, sorted(latest.values()), True, lambda total, cents: total + cents)


def distributed(spans, claims, partitions, fixes):
    """The new job. Rows reach a key in whatever order the partitions finish."""
    rng = random.Random(partitions)
    parts = [claims[i::partitions] for i in range(partitions)]
    rng.shuffle(parts)
    latest = {}
    for part in parts:
        for row in part:
            claim = row[1]
            rank = (lambda r: (r[4], r[0])) if fixes.order else (lambda r: r[4])
            if claim not in latest or rank(row) > rank(latest[claim]):
                latest[claim] = row
    rows = set()
    for i in range(partitions):
        for member, plan, start, end in spans[i::partitions]:
            for month in _months(start, end):
                rows.add((member, month, plan) if fixes.spans else (member, month, plan, i))
    rows = [r[:3] for r in sorted(rows)]
    kept = [r for part in parts for r in part if latest[r[1]] == r]
    if fixes.money:
        money = lambda total, cents: total + cents  # noqa: E731
    else:
        money = lambda total, cents: _float32(total + _float32(cents))  # noqa: E731
    return _table(rows, kept, fixes.blank, money)
