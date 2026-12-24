"""Which shared control to build first, when one team builds them one after another."""
from . import catalogue as cat
from . import flow, plan
from .design import Design


def live_rates(d: Design) -> dict:
    """Smallest sets of controls that let a design go live -> what it then earns a week."""
    kinds = sorted({u for _, u in flow.offers(d)})
    zero = {u: 0 for u in cat.CONTROLS}
    base = flow.metrics(d, frozenset()).monthly_usd
    rates = {}
    for bits in sorted(range(1 << len(kinds)), key=lambda b: (b.bit_count(), b)):
        have = frozenset(k for i, k in enumerate(kinds) if bits >> i & 1)
        below = max((r for s, r in rates.items() if s <= have), default=None)
        best = plan.solve(d, frozenset(), weeks=zero, allowed=have)
        if best:
            added = flow.metrics(d, best.placed).monthly_usd - base
            rate = max(0.0, d.value_per_month - added) * 12 / 52
            if below is None or rate > below + 1e-9:
                rates[have] = rate
    return rates


def rates_table(designs):
    return [live_rates(d) for d in designs]


def _rate(rates: dict, have: frozenset) -> float:
    return max((r for s, r in rates.items() if s <= have), default=0.0)


def _weeks(weeks: dict, use: str) -> float:
    return float(weeks.get(use, cat.CONTROLS[use].weeks))


def value_of(table, uses, weeks, built, horizon) -> float:
    have, now, total = frozenset(built), 0.0, 0.0
    for use in uses:
        span = min(_weeks(weeks, use), horizon - now)
        total += span * sum(_rate(t, have) for t in table)
        now += span
        have |= {use}
    return total + (horizon - now) * sum(_rate(t, have) for t in table)


def build(designs: list[Design], weeks: dict, built: frozenset, horizon: float,
          table: list | None = None) -> dict:
    table = rates_table(designs) if table is None else table
    useful = sorted(set().union(*(s for t in table for s in t)) - built, key=list(cat.CONTROLS).index) if table else []
    memo: dict = {}

    def rate(have):
        return sum(_rate(t, have) for t in table)

    def best(have: frozenset, now: float) -> tuple[float, tuple]:
        """Value from here to the horizon, and the order that earns it. Weeks depend only on what is built."""
        if have in memo:
            return memo[have]
        top = ((horizon - now) * rate(have), ())
        for use in useful:
            span = _weeks(weeks, use)
            if use in have or now + span >= horizon:
                continue
            rest, tail = best(have | {use}, now + span)
            total = span * rate(have) + rest
            if total > top[0] + 0.01:
                top = (total, (use, *tail))
        memo[have] = top
        return top

    value, uses = best(frozenset(built), 0.0)
    asked = {u: [d.name for d, t in zip(designs, table) if any(u in s for s in t)] for u in cat.CONTROLS}
    popular = sorted((u for u in useful), key=lambda u: (-len(asked[u]), list(cat.CONTROLS).index(u)))
    popular_uses, now = [], 0.0
    for u in popular:
        if now + _weeks(weeks, u) < horizon:
            popular_uses.append(u)
            now += _weeks(weeks, u)

    order, have, now = [], frozenset(built), 0.0
    for i, use in enumerate(uses):
        before = have
        have, start, now = have | {use}, now, now + _weeks(weeks, use)
        releases = [d.name for d, t in zip(designs, table) if _live(t, have) and not _live(t, before)]
        gain = rate(have) - rate(before)
        order.append({"use": use, "starts": start, "ends": now, "releases": releases, "week_usd": gain,
                      "asked_by": asked[use], "why": _why(releases, gain, uses, i, designs, table, before)})
    stages = [(0.0, frozenset(built))]
    for step in order:
        stages.append((step["ends"], stages[-1][1] | {step["use"]}))
    going = [{"name": d.name, "value_per_month": d.value_per_month,
              "week": next((w for w, s in stages if _live(t, s)), None),
              "why": "" if _live(t, have) else "No set of controls fits its limits. Open its review." if not t else
              "Its controls are not worth building in this time."} for d, t in zip(designs, table)]
    return {
        "order": order, "value_usd": value, "horizon": horizon,
        "popular_usd": value_of(table, popular_uses, weeks, built, horizon), "popular": popular_uses,
        "live_now": [d.name for d, t in zip(designs, table) if _live(t, frozenset(built))],
        "skip": [{"use": u, "why": _skip(asked[u], u in useful, now + _weeks(weeks, u) >= horizon)}
                 for u in cat.CONTROLS if u not in uses and u not in built],
        "designs": going,
    }


def _live(rates: dict, have: frozenset) -> bool:
    return any(s <= have for s in rates)


def _why(releases, gain, uses, i, designs, table, before) -> str:
    if releases:
        return f"With it, {' and '.join(releases)} can go live. That is worth ${gain:,.0f} a week."
    if gain > 1:
        return f"Replaces a dearer control that is already in use. Saves ${gain:,.0f} a week."
    have = before | {uses[i]}
    for later in uses[i + 1:]:
        have |= {later}
        for d, t in zip(designs, table):
            for s in t:
                if s <= have and uses[i] in s:
                    others = [cat.CONTROLS[u].title for u in uses if u in s and u != uses[i]]
                    return f"Releases nothing alone. {d.name} needs it together with: {', '.join(others)}."
    return "Needed by a later step."


def _skip(asked, useful, late) -> str:
    if not asked:
        return "No design in this list needs it."
    if late:
        return "It would be ready too late to earn anything in this time."
    return f"It could help {', '.join(asked)}, but other controls in the plan do the job for less."
