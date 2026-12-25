"""Pick one way out per change so that the week is worth the most inside the days and the breakage limit."""
import datetime as dt
from dataclasses import dataclass, field

import numpy as np

from .contract import breaks
from .models import TEAMS, Change, Plan

EPS = 1e-9
TRIES = 60_000  # combinations tried for the plan itself
QUICK = 4_000  # and for each "what if" beside it
LABEL = {"ship": "Ship now", "keep": "Keep the old response too", "patch": "Patch old apps first",
         "wait": "Wait", "drop": "Leave out"}


@dataclass
class Option:
    kind: str
    broken: np.ndarray  # share of each version's users who lose the screen, by week
    value: float
    harm: float
    work: float
    days: dict[str, float] = field(default_factory=dict)
    until: int | None = None
    possible: bool = True
    why_not: str = ""

    @property
    def score(self) -> float:
        return self.value - self.harm - self.work


def version(v: str) -> tuple[int, ...]:
    parts = [int(x) for x in v.split(".")]
    while parts and not parts[-1]:
        parts.pop()
    return tuple(parts)


def weekly_keep(users: list[int], stuck: int) -> float:
    """Share of the people who can update but are still on this version a week later."""
    above = [max(u - stuck, 0) for u in users]
    base = sum(above[:-1])
    return min(sum(above[1:]) / base, 1.0) if base else 1.0


def forecast(p: Plan, wall: str | None = None) -> tuple[np.ndarray, float]:
    """Users per version and week, and the number of people an update wall loses."""
    users = np.zeros((len(p.builds), p.weeks))
    newest = {}
    for i, b in enumerate(p.builds):
        if b.platform not in newest or version(b.version) > version(p.builds[newest[b.platform]].version):
            newest[b.platform] = i
    lost = 0.0
    for i, b in enumerate(p.builds):
        now, top = b.users[-1], newest[b.platform]
        if i == top:
            users[i] += now
        elif wall and version(b.version) < version(wall):
            moved = (now - b.stuck) * (1 - p.quit_pct / 100)
            lost += now - moved
            users[top] += moved
        else:
            curve = b.stuck + (now - b.stuck) * weekly_keep(b.users, b.stuck) ** np.arange(p.weeks)
            users[i] += curve
            users[top] += now - curve
    return users, lost


def broken_by(p: Plan, c: Change) -> np.ndarray:
    return np.array([bool(breaks(b.reads, c.endpoint, c.before, c.after)["problems"]) for b in p.builds], float)


def patch_need(p: Plan, c: Change, hit: np.ndarray) -> float:
    return c.patch_days * len({b.runtime for b, h in zip(p.builds, hit, strict=True) if h and b.runtime})


def total_users(p: Plan) -> int:
    return sum(b.users[-1] for b in p.builds)


def people_limit(p: Plan) -> float:
    return total_users(p) * p.limit_pct / 100


def worth_keeping(by_week: list[Option]) -> list[Option]:
    """From the best week on. A later week breaks fewer phones, which another change may need; an earlier one
    breaks more and is worth less."""
    if not by_week:
        return []
    best = max(range(len(by_week)), key=lambda i: by_week[i].score)
    return by_week[best:]


def ways(p: Plan, c: Change, users: np.ndarray, hit: np.ndarray, extra: float = 0) -> list[Option]:
    """Every way to handle one change on its own. `extra` people are already lost to an update wall."""
    weeks, limit = p.weeks, people_limit(p) - extra
    patchable = np.array([bool(b.runtime) for b in p.builds])
    share = hit.copy()
    if c.patched_pct is not None:
        share[patchable] *= 1 - c.patched_pct / 100
    full = np.repeat(share[:, None], weeks, 1)
    affected = (users * full).sum(0)
    done = sum(c.work.values()) * p.day_cost
    value = c.value_per_week

    def option(kind, broken, start, days, more=0.0, **kw):
        harm = float((users * broken).sum()) * c.loss_per_user_week
        return Option(kind, broken, value * (weeks - start), harm, done + more, days, **kw)

    def from_week(k):
        late = full.copy()
        late[:, :k] = 0
        return late

    nobody = affected.max() <= EPS
    peak = 100 * affected.max() / total_users(p)
    fits = bool(affected.max() <= limit + EPS)
    out = [option("ship", full, 0, dict(c.work), possible=fits,
                  why_not="" if fits else f"{peak:.1f}% of app users would lose it. The limit is {p.limit_pct:g}%.")]
    # First week from which the people left behind stay under the limit.
    safe = next((k for k in range(weeks) if affected[k:].max() <= limit + EPS), None)

    days = {t: c.work.get(t, 0) + c.keep_old.get(t, 0) for t in TEAMS}
    build = sum(c.keep_old.values()) * p.day_cost
    if nobody:
        out.append(option("keep", full, 0, days, build, possible=False, why_not="No app version breaks."))
    else:
        first = weeks if safe is None else max(safe, 1)
        out += worth_keeping([option("keep", from_week(k), 0, days, build + k * c.carry_days * p.day_cost,
                                     until=k if k < weeks else None) for k in range(first, weeks + 1)])

    need = patch_need(p, c, hit)
    left = np.where(patchable, share * (1 - p.patch_reach_pct / 100), share)
    broken = np.repeat(left[:, None], weeks, 1)
    behind = (users * broken).sum(0).max()
    why = ""
    if nobody:
        why = "No app version breaks."
    elif c.patched_pct is not None:
        why = f"Already sent. It reached {c.patched_pct:g}% of the phones."
    elif not need and not (hit * patchable).any():
        why = "None of the versions that break can take a patch."
    elif behind > limit + EPS:
        why = f"{100 * behind / total_users(p):.1f}% would still lose it. The limit is {p.limit_pct:g}%."
    out.append(option("patch", broken, 0, {**c.work, "mobile": c.work.get("mobile", 0) + need}, need * p.day_cost,
                      possible=not why, why_not=why))

    if safe is None:
        out.append(option("wait", full, 0, {}, possible=False,
                          why_not=f"More than {p.limit_pct:g}% are still on versions that break after {weeks} weeks."))
    else:
        out += worth_keeping([option("wait", from_week(k), k, {}, until=k) for k in range(max(safe, 1), weeks)])
        if weeks == 1:
            out.append(option("wait", full, 0, {}, possible=False, why_not="The plan covers one week only."))
    out.append(Option("drop", np.zeros_like(full), 0, 0, 0))
    return out


def room(p: Plan, hits: list[np.ndarray]) -> dict[str, float]:
    """Free days left once patches that already went out are paid for."""
    left = {t: p.free_days.get(t, 0) for t in TEAMS}
    left["mobile"] -= sum(patch_need(p, c, h) for c, h in zip(p.changes, hits, strict=True)
                          if c.patched_pct is not None)
    return {t: max(d, 0) for t, d in left.items()}


def search(p: Plan, users: np.ndarray, menus: list[list[Option]], left: dict[str, float],
           cap: np.ndarray, tries: int) -> tuple[float, list[Option], bool] | None:
    """Depth first over the menus, best first, cutting a branch that cannot beat the best plan found.
    The last value is False when the tries ran out first."""
    # A menu of one is a choice made by hand. It goes first, so the others only ever fill what it leaves.
    order = sorted(range(len(menus)), key=lambda i: (len(menus[i]) > 1, -max((o.score for o in menus[i]), default=0)))
    menus_sorted = [sorted(menus[i], key=lambda o: -o.score) for i in order]
    tail = [0.0]
    for m in reversed(menus_sorted):
        tail.append(tail[-1] + m[0].score if m else -np.inf)
    tail.reverse()
    best: list = [-np.inf, None]
    count = 0
    need = {id(o): [o.days.get(t, 0) for t in TEAMS] for m in menus for o in m}
    room_left = [left[t] + EPS for t in TEAMS]
    top = cap + EPS

    def go(i, score, used, broken, picked):
        nonlocal count
        if score + tail[i] <= best[0] + EPS:
            return
        if i == len(menus_sorted):
            best[:] = [score, list(picked)]
            return
        for o in menus_sorted[i]:
            if score + o.score + tail[i + 1] <= best[0] + EPS:
                return  # sorted, so the ones after it are worth no more
            count += 1
            if count > tries and best[1] is not None:
                return
            now = [u + d for u, d in zip(used, need[id(o)], strict=True)]
            if any(n > r for n, r in zip(now, room_left, strict=True)):
                continue
            both = np.maximum(broken, o.broken)
            if (np.einsum("ij,ij->j", users, both) > top).any():
                continue
            go(i + 1, score + o.score, now, both, [*picked, o])

    go(0, 0.0, [0.0] * len(TEAMS), np.zeros_like(users), [])
    if best[1] is None:
        return None
    picked = [None] * len(menus)
    for o, i in zip(best[1], order, strict=True):
        picked[i] = o
    return best[0], picked, count <= tries


@dataclass
class Solved:
    score: float
    picked: list[Option]
    menus: list[list[Option]]
    users: np.ndarray
    lost: float
    left: dict[str, float]
    exact: bool

    def broken(self) -> np.ndarray:
        """People who lose at least one screen, by week. One phone counts once."""
        worst = np.zeros_like(self.users)
        for o in self.picked:
            worst = np.maximum(worst, o.broken)
        return (self.users * worst).sum(0) + self.lost


def solve(p: Plan, hits: list[np.ndarray], wall: str | None = None, tries: int = QUICK) -> Solved | None:
    users, lost = forecast(p, wall)
    cap = np.full(p.weeks, people_limit(p) - lost)
    if cap[0] < -EPS:
        return None
    left = room(p, hits)
    menus = [ways(p, c, users, h, lost) for c, h in zip(p.changes, hits, strict=True)]
    offered, forced = [], []
    for c, menu in zip(p.changes, menus, strict=True):
        mine = [o for o in menu if o.kind == c.locked] if c.locked else []
        if mine:
            forced.append(max(mine, key=lambda o: o.score))
            offered.append([forced[-1]])
        else:
            offered.append([o for o in menu if o.possible])
    # A choice made by hand may pass the limits. The others must then not make it worse.
    if forced:
        worst = np.zeros_like(users)
        for o in forced:
            worst = np.maximum(worst, o.broken)
        cap = np.maximum(cap, (users * worst).sum(0))
        left = {t: max(left[t], sum(o.days.get(t, 0) for o in forced)) for t in TEAMS}
    found = search(p, users, offered, left, cap, tries)
    if not found:
        return None
    return Solved(found[0] - lost * p.app_value_per_user_week * p.weeks, found[1], menus, users, lost, room(p, hits),
                  found[2])


def wall_versions(p: Plan, hits: list[np.ndarray]) -> list[str]:
    """Versions below which everyone could be made to update, where that would spare a phone that breaks."""
    hurt = [b for i, b in enumerate(p.builds) if any(h[i] for h in hits)]
    top = {}
    for b in p.builds:
        top[b.platform] = max(top.get(b.platform, ()), version(b.version))
    names = {version(b.version): b.version for b in p.builds}
    return [names[v] for v in sorted(names)
            if any(version(b.version) < v for b in hurt) and all(t >= v for t in top.values())]


def best_plan(p: Plan, hits: list[np.ndarray], tries: int = QUICK) -> tuple[str | None, Solved]:
    wall, best = None, solve(p, hits, None, tries)
    exact = best is None or best.exact
    for v in wall_versions(p, hits):
        s = solve(p, hits, v, tries // 4)
        exact = exact and (s is None or s.exact)
        if s and (best is None or s.score > best.score + EPS):
            wall, best = v, s
    assert best is not None  # leaving everything out always fits
    best.exact = exact
    return wall, best


def day(p: Plan, week: int) -> str:
    return (p.week_of + dt.timedelta(weeks=week)).isoformat()


def public(p: Plan, o: Option, users: np.ndarray) -> dict:
    return {
        "kind": o.kind, "label": LABEL[o.kind], "value": o.value, "harm": o.harm, "work": o.work, "score": o.score,
        "days": {t: d for t, d in o.days.items() if d}, "until_week": o.until,
        "until": day(p, o.until) if o.until is not None else None,
        "feasible": o.possible, "why_not": o.why_not,
        "people_peak": float((users * o.broken).sum(0).max()),
    }


def shortlist(menu: list[Option], chosen: Option | None = None) -> list[Option]:
    """One option per kind: the chosen one, else the best."""
    kinds: dict[str, Option] = {}
    for o in menu:
        kinds.setdefault(o.kind, o)
    if chosen:
        kinds[chosen.kind] = chosen
    return list(kinds.values())


def options(p: Plan, c: Change) -> list[dict]:
    users, _ = forecast(p)
    return [public(p, o, users) for o in shortlist(ways(p, c, users, broken_by(p, c)))]


def count(n: float, word: str) -> str:
    return f"{n:g} {word}{'' if n == 1 else 's'}"


def verdict(o: Option, got: Option, s: Solved) -> str:
    """Why an option was not taken for this change, with the other changes as they are in the plan."""
    if o is got:
        return ""
    if not o.possible:
        return o.why_not
    rest = {t: max(s.left[t] - sum(x.days.get(t, 0) for x in s.picked) + got.days.get(t, 0), 0) for t in TEAMS}
    short = [f"{count(o.days[t], f'{t} day')} and {rest[t]:g} {'is' if rest[t] == 1 else 'are'} left"
             for t in TEAMS if o.days.get(t, 0) > rest[t] + EPS]
    if short:
        return "Needs " + ", and ".join(short) + " after the other changes."
    if o.score <= got.score + EPS:
        return f"Worth ${got.score - o.score:,.0f} less."
    return "Would pass the limit together with the other changes."


def unchecked(p: Plan, c: Change) -> str:
    """Why "breaks nothing" proves nothing here. Empty when every version that reads the endpoint could be checked."""
    if not any(b.reads.get(c.endpoint) for b in p.builds):
        return f"No app version lists {c.endpoint}, so nothing was checked."
    empty = {path: None for b in p.builds for path in breaks(b.reads, c.endpoint, c.before, c.after)["unproven"]}
    return f"The sample response has an empty list, so {', '.join(empty)} was not checked." if empty else ""


def needed_reach(p: Plan, s: Solved, at: int, hit: np.ndarray) -> int | None:
    """Lowest share of phones, in whole percent, that must have the patch before the server may change."""
    others = np.zeros_like(s.users)
    for i, o in enumerate(s.picked):
        if i != at:
            others = np.maximum(others, o.broken)
    patchable = np.array([bool(b.runtime) for b in p.builds])
    for pct in range(101):
        mine = np.where(patchable, hit * (1 - pct / 100), hit)[:, None]
        if (s.users * np.maximum(others, mine)).sum(0).max() + s.lost <= people_limit(p) + EPS:
            return pct
    return None


def advise(p: Plan) -> dict:
    hits = [broken_by(p, c) for c in p.changes]
    wall, s = best_plan(p, hits, TRIES)
    everyone = total_users(p)
    base, _ = forecast(p)

    asked = np.zeros_like(base)
    for h in hits:
        asked = np.maximum(asked, h[:, None])
    asked_people = (base * asked).sum(0)

    free = p.model_copy(update={"changes": [c.model_copy(update={"locked": None}) for c in p.changes]})
    by_hand = any(c.locked for c in p.changes)
    ideal = best_plan(free, hits)[1].score if by_hand else s.score

    decisions = []
    for i, (c, h, menu, got) in enumerate(zip(p.changes, hits, s.menus, s.picked, strict=True)):
        better = max((o for o in menu if o.possible), key=lambda o: o.score)
        why = verdict(better, got, s) if better.score > got.score + EPS else ""
        against = 0.0
        if c.locked:
            alone = [x.model_copy(update={"locked": None}) if x.id == c.id else x for x in p.changes]
            against = best_plan(p.model_copy(update={"changes": alone}), hits)[1].score - s.score
        decisions.append({
            "id": c.id, "title": c.title, **public(p, got, s.users),
            "unchecked": unchecked(p, c),
            "breaks": [b.name for b, x in zip(p.builds, h, strict=True) if x],
            "people_now": float((base[:, 0] * h).sum()),
            "options": [public(p, o, s.users) | {"verdict": verdict(o, got, s), "chosen": o is got}
                        for o in shortlist(menu, got)],
            "blocked_by": why, "better": LABEL[better.kind] if why else "",
            "needs_reach": needed_reach(p, s, i, h) if got.kind == "patch" or c.patched_pct is not None else None,
            "locked": bool(c.locked), "against_advice": against, "patched_pct": c.patched_pct,
        })

    broken = s.broken()
    used = {t: sum(o.days.get(t, 0) for o in s.picked) for t in TEAMS}
    violations = []
    if broken.max() > people_limit(p) + EPS:
        violations.append(f"{100 * broken.max() / everyone:.1f}% of app users lose a screen. "
                          f"The limit is {p.limit_pct:g}%.")
    violations += [f"The plan needs {used[t]:g} {t} days and {s.left[t]:g} are free."
                   for t in TEAMS if used[t] > s.left[t] + EPS]

    walls = []
    for v in wall_versions(p, hits):
        lost = forecast(p, v)[1]
        w = solve(p, hits, v)
        walls.append({
            "version": v, "lost": lost, "feasible": w is not None, "score": w.score if w else None,
            "blocked": sum(b.users[-1] for b in p.builds if version(b.version) < version(v)),
            "lost_pct": 100 * lost / everyone, "cost": lost * p.app_value_per_user_week * p.weeks,
        })

    return {
        "score": s.score, "exact": s.exact, "ideal": ideal, "wall": wall, "decisions": decisions, "walls": walls,
        "violations": violations, "users_now": everyone,
        "broken_pct_peak": 100 * float(broken.max()) / everyone,
        "broken_people_peak": float(broken.max()),
        "as_asked": {"broken_pct_peak": 100 * float(asked_people.max()) / everyone,
                     "broken_people_peak": float(asked_people.max())},
        "days": {t: {"used": used[t], "free": s.left[t]} for t in TEAMS},
        "more_days": more_days(p, hits, s),
        "builds": [{"name": b.name, "now": b.users[-1], "stuck": b.stuck, "patchable": bool(b.runtime),
                    "keep": weekly_keep(b.users, b.stuck), "by_week": [round(float(x), 1) for x in row],
                    "cells": [breaks(b.reads, c.endpoint, c.before, c.after) for c in p.changes]}
                   for b, row in zip(p.builds, base, strict=True)],
        "week_dates": [day(p, w) for w in range(p.weeks)],
    }


def more_days(p: Plan, hits: list[np.ndarray], now: Solved) -> list[dict]:
    """The smallest number of extra days, up to three, that makes the plan worth more, for each team."""
    out = []
    for t in TEAMS:
        row = {"team": t, "days": None, "gain": 0.0, "moves": []}
        for n in (1, 2, 3):
            q = p.model_copy(update={"free_days": {**p.free_days, t: p.free_days.get(t, 0) + n}})
            _, s = best_plan(q, hits)
            if s.score > now.score + 0.5:
                row |= {"days": n, "gain": s.score - now.score,
                        "moves": [{"title": c.title, "from": a.kind, "to": b.kind}
                                  for c, a, b in zip(p.changes, now.picked, s.picked, strict=True)
                                  if a.kind != b.kind or a.until != b.until]}
                break
        out.append(row)
    return out


