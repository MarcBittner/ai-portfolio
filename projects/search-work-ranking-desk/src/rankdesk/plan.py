"""One ranked list for the month: the set of work worth most that the three teams can finish."""
from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from .export import parse
from .models import TEAMS, Request, Workspace
from .outcome import assess, delivery
from .results import measure

TICKET_HOURS = {"dev": 2, "content": 1, "claims": 0}
SMALL_HOURS = 4
PAYBACK_MONTHS = 12
KIND_NAMES = {"title": "title changes", "refresh": "refreshes", "citation": "citation edits", "fix": "fixes"}


@dataclass
class Unit:
    id: str
    members: list[str]
    value: float
    hours: dict[str, float]
    pages: set[str] = field(default_factory=set)
    needs: set[str] = field(default_factory=set)
    pinned: bool = False
    gross: float = 0.0


def solve(units: list[Unit], have: dict[str, float], force: set[str] = frozenset()) -> set[str] | None:
    """The best set of units, or None when the forced ones cannot all be done."""
    if not units:
        return set()
    index = {u.id: i for i, u in enumerate(units)}
    lines, upper = [], []

    def limit(weights: dict[int, float], most: float) -> None:
        line = np.zeros(len(units))
        for i, w in weights.items():
            line[i] = w
        lines.append(line)
        upper.append(most)

    for t in TEAMS:
        limit({i: u.hours[t] for i, u in enumerate(units)}, have[t])
    by_page = defaultdict(list)
    for i, u in enumerate(units):
        for p in u.pages:
            by_page[p].append(i)
        for n in u.needs:
            limit({i: 1, index[n]: -1}, 0)
    for users in by_page.values():
        if len(users) > 1:
            limit({i: 1 for i in users}, 1)
    # The tiny charge per hour breaks ties towards less work and keeps groundwork out until something needs it.
    cost = np.array([-u.value + 1e-4 * sum(u.hours.values()) + 1e-5 for u in units])
    low = np.array([1.0 if u.id in force else 0.0 for u in units])
    res = milp(cost, integrality=np.ones(len(units)), bounds=Bounds(low, 1), options={"time_limit": 2, "mip_rel_gap": 0},
               constraints=LinearConstraint(np.array(lines), ub=np.array(upper)))
    if res.x is None:
        return None
    return {u.id for u, x in zip(units, res.x, strict=True) if x > 0.5}


def hours_text(hours: dict[str, float]) -> str:
    return ", ".join(f"{hours[t]:g} {t}" for t in TEAMS if hours[t]) or "no hours"


def _batches(live: list[Request], facts: dict, small_value: float) -> tuple[list[list[Request]], list[Request]]:
    linked = {n for r in live for n in r.needs}

    def small(r: Request) -> bool:
        f = facts[r.id]
        return (r.kind in KIND_NAMES and not r.pinned and not r.needs and r.id not in linked
                and f["value"] < small_value and sum(f["hours"].values()) <= SMALL_HOURS)

    busy = {p for r in live if not small(r) for p in facts[r.id]["pages"]}
    groups = defaultdict(list)
    for r in live:
        pages = set(facts[r.id]["pages"])
        if small(r) and not pages & busy:
            busy |= pages
            groups[r.kind, facts[r.id]["site"]].append(r)
    batches = [g for g in groups.values() if len(g) > 1]
    batched = {r.id for g in batches for r in g}
    return batches, [r for r in live if r.id not in batched]


def build(ws: Workspace) -> dict:
    rows, notes = parse(ws.export, ws.settings.brand_terms)
    hour_cost = ws.settings.hour_cost
    measured = [measure(r) for r in ws.results]
    shares = delivery(measured)
    have = {t: getattr(ws.settings, t) for t in TEAMS}
    reqs = {r.id: r for r in ws.requests}
    counted = frozenset(r["kind"] for r in measured if r["counts"])
    facts = {r.id: assess(r, rows, ws.settings, shares, measured=counted) for r in ws.requests}

    # A director may overrule the ranking, never the claims check or a missing number.
    for r in ws.requests:
        if r.pinned and facts[r.id]["status"] == "drop":
            facts[r.id]["status"] = "eligible"
    changed = True
    while changed:
        changed = False
        for r in ws.requests:
            stuck = next((n for n in r.needs if facts[n]["status"] != "eligible"), None)
            if facts[r.id]["status"] == "eligible" and stuck:
                facts[r.id].update(status="held", reason=f"Waits for {stuck}, which cannot start.")
                changed = True

    live = [r for r in ws.requests if facts[r.id]["status"] == "eligible"]
    batches, single = _batches(live, facts, ws.settings.small_value)
    units = []
    titles = {r.id: r.title for r in ws.requests}
    taken = set(reqs)
    for i, group in enumerate([*batches, *([r] for r in single)], 1):
        hours = {t: sum(facts[r.id]["hours"][t] for r in group) for t in TEAMS}
        hours = {t: h + TICKET_HOURS[t] if h else 0 for t, h in hours.items()}
        uid = group[0].id
        if len(group) > 1:
            uid = f"B-{i}"
            while uid in taken:
                uid += "x"
            taken.add(uid)
            titles[uid] = f"Batch of {len(group)} small {KIND_NAMES[group[0].kind]} on {facts[group[0].id]['site']}"
        gross = sum(facts[r.id]["value"] for r in group)
        units.append(Unit(uid, [r.id for r in group], gross - sum(hours.values()) * hour_cost / PAYBACK_MONTHS, hours,
                          set() if group[0].kind == "groundwork" else {p for r in group for p in facts[r.id]["pages"]},
                          {n for r in group for n in r.needs}, group[0].pinned, gross))
    by_id = {u.id: u for u in units}

    def worth(chosen: set[str]) -> float:
        return sum(by_id[i].value for i in chosen)

    pins = {u.id for u in units if u.pinned}
    chosen, pin_note = solve(units, have, pins), ""
    if chosen is None:
        asked = {t: sum(by_id[i].hours[t] for i in pins) for t in TEAMS}
        pin_note = (f"The forced requests cannot all be done: they need {hours_text(asked)} hours, or change the same page. "
                    "The list below ignores them.")
        pins, chosen = set(), solve(units, have) or set()

    def ground(u: Unit) -> bool:
        return reqs[u.members[0]].kind == "groundwork"

    demand = {t: sum(u.hours[t] for u in units if u.value > 0 or u.id in pins or ground(u)) for t in TEAMS}
    price = {t: max(1.0, demand[t] / max(have[t], 1)) for t in TEAMS}

    def rate(u: Unit) -> float:
        return u.value / max(sum(u.hours[t] * price[t] for t in TEAMS), 0.25)

    def ordered(group: list[Unit]) -> list[Unit]:
        out: list[Unit] = []

        def place(u: Unit) -> None:
            if u in out:
                return
            for n in sorted(u.needs):
                if by_id[n] in group:
                    place(by_id[n])
            out.append(u)

        paid = [u for u in group if u.value > 0] + [u for u in group if u.value <= 0]
        for u in sorted(paid, key=lambda u: -rate(u)):
            place(u)
        return out

    items = []

    def item(u: Unit, status: str, reason: str, **extra) -> dict:
        parts = [facts[m] for m in u.members]
        return {"id": u.id, "title": titles[u.id], "status": status, "reason": reason, "members": u.members,
                "clicks": sum(p["clicks"] for p in parts), "views": sum(p["views"] for p in parts), "value": u.gross,
                "asked": sum(reqs[m].asked_clicks for m in u.members), "hours": u.hours, "per_hour": rate(u),
                "pinned": u.id in pins, "cost": None, "displaces": [], **extra}

    done = [by_id[i] for i in chosen]
    names = {u.id: titles[u.id] for u in units}
    for u in ordered(done):
        extra = {}
        waiting = sorted(d.id for d in done if u.id in d.needs)
        why = f"Leaves ${rate(u):,.0f} a month for each hour after paying for the work, with scarce hours counted higher."
        if ground(u):
            why = f"Earns nothing alone. {', '.join(waiting)} cannot start without it." if waiting else "Forced into the month."
        if u.id in pins:
            free = solve(units, have, pins - {u.id}) or set()
            extra = {"cost": max(0.0, worth(free) - worth(chosen)),
                     "displaces": [{"id": i, "title": names[i]} for i in sorted(free - chosen)]}
            why = "Forced into the month."
        items.append(item(u, "do", why, **extra))
    waiting = []
    for u in ordered([u for u in units if u.id not in chosen]):
        clash = next((by_id[c] for c in sorted(chosen) if by_id[c].pages & u.pages), None)
        forced = solve(units, have, pins | {u.id})
        if clash:
            page = min(clash.pages & u.pages)
            first = reqs[clash.members[0]]
            if first.kind == "merge" and page in facts[first.id]["pages"][1:]:
                why = f"{clash.id} retires {page} this month. Work on it would be thrown away."
            else:
                why = (f"{clash.id} changes {page} this month. Two changes at once would hide which one worked. "
                       "Look again after its 28-day check.")
            waiting.append(item(u, "held", why))
        elif u.value <= 0 and not ground(u):
            spent = sum(u.hours.values())
            waiting.append(item(u, "drop", f"Does not pay back. {spent:g} hours cost ${spent * hour_cost:,.0f} and a year of it "
                                           f"returns ${u.gross * PAYBACK_MONTHS:,.0f}."))
        elif forced is None:
            waiting.append(item(u, "next", f"Does not fit the month{' beside the forced work' if pins else ''}: "
                                           f"it needs {hours_text(u.hours)} hours"
                                           + (", plus the work it waits for." if u.needs else ".")))
        elif ground(u):
            waiting.append(item(u, "next", "Earns nothing alone, and no work that needs it made the month."))
        else:
            out = sorted(chosen - forced)
            lost = max(0.0, worth(chosen) - worth(forced))
            waiting.append(item(u, "next", f"To fit it, {', '.join(out) or 'nothing'} would leave and the month would be worth "
                                           f"${lost:,.0f} less.", cost=lost,
                                displaces=[{"id": i, "title": names[i]} for i in out]))
    items += [w for w in waiting if w["status"] == "next"] + [w for w in waiting if w["status"] in ("held", "drop")]
    for rank, i in enumerate((i for i in items if i["status"] in ("do", "next")), 1):
        i["rank"] = rank
    for status in ("held", "blocked", "drop"):
        for r in ws.requests:
            f = facts[r.id]
            if f["status"] == status:
                u = Unit(r.id, [r.id], 0, f["hours"], gross=f["value"])
                items.append(item(u, status, f["reason"]))
    order = {"do": 0, "next": 1, "held": 2, "blocked": 3, "drop": 4}
    items.sort(key=lambda i: order[i["status"]])
    for i in items:
        i.setdefault("rank", None)

    used = {t: sum(u.hours[t] for u in done) for t in TEAMS}
    seen = sorted({r.page.partition("/")[0] for r in rows})
    return {"items": items, "facts": facts, "results": measured, "notes": notes, "pin_note": pin_note, "delivery": shares,
            "teams": {t: {"have": have[t], "used": used[t], "asked": demand[t], "price": price[t]} for t in TEAMS},
            "totals": {"asked": sum(r.asked_clicks for r in ws.requests), "clicks": sum(f["clicks"] for f in facts.values() if f["status"] == "eligible"),
                       "month_clicks": sum(i["clicks"] for i in items if i["status"] == "do"),
                       "month_views": sum(i["views"] for i in items if i["status"] == "do"), "month_value": worth(chosen)},
            "data": {"rows": len(rows), "hosts": seen, "views": sum(r.impressions for r in rows),
                     "brand_clicks": sum(r.clicks for r in rows if r.brand), "clicks": sum(r.clicks for r in rows)}}
