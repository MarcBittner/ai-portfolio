"""Chooses which shared safeguards to build and which projects go live, within a number of architect weeks."""
from dataclasses import dataclass, field
from itertools import combinations

from .fixes import DEFAULT_COSTS, SHARED, clearing_sets
from .model import Design

MAX_WEEKS = 60


@dataclass
class Project:
    id: str
    design: Design
    choice: str = "plan"
    sets: list[frozenset[str]] = field(default_factory=list)

    def __post_init__(self):
        self.sets = clearing_sets(self.design)


@dataclass(order=True)
class Best:
    hours: int
    minus_cost: int
    fewer_builds: int
    built: tuple[str, ...] = field(compare=False)
    live: tuple[int, ...] = field(compare=False)


class Planner:
    """Costs are counted in half weeks, so that all sums are exact."""

    def __init__(self, projects: list[Project], costs: dict):
        self.projects = projects
        self.build = {k: round(v["build"] * 2) for k, v in costs.items()}
        self.adopt = {k: round(v["adopt"] * 2) for k, v in costs.items()}

    def way(self, p: Project, built, without=None) -> tuple[int, frozenset[str]] | None:
        ways = [(sum(self.adopt[f] for f in s), len(s), sorted(s), s) for s in p.sets
                if without not in s and all(f in built for f in s if f in SHARED)]
        if not ways:
            return None
        cost, _, _, s = min(ways)
        return cost, s

    def table(self, cap: int, musts: bool = True, allowed=tuple(SHARED), needs=None) -> list[Best | None]:
        """The best plan for each number of half weeks from 0 to cap. None where the musts do not fit."""
        used = {f for p in self.projects if p.choice != "hold" for s in p.sets for f in s if f in SHARED} & set(allowed)
        if needs:
            used.add(needs)
        used = [k for k in SHARED if k in used]
        best: list[Best | None] = [None] * (cap + 1)
        for n in range(len(used) + 1):
            for built in combinations(used, n):
                if needs and needs not in built:
                    continue
                start = sum(self.build[k] for k in built)
                rows: list[tuple[int, int, tuple] | None] = [None] * (cap + 1)
                if start > cap:
                    continue
                rows[start] = (0, 0, ())
                possible = True
                for i, p in enumerate(self.projects):
                    if p.choice == "hold":
                        continue
                    way, must = self.way(p, built), musts and p.choice == "must"
                    if way is None:
                        possible = possible and not must
                        continue
                    new = [None] * (cap + 1) if must else list(rows)
                    for c in range(cap + 1 - way[0]):
                        if rows[c] is not None:
                            h, m, live = rows[c]
                            cand = (h + p.design.hours_returned_per_week, m - 1, (*live, i))
                            old = new[c + way[0]]
                            if old is None or cand[0] > old[0]:
                                new[c + way[0]] = cand
                    rows = new
                if not possible:
                    continue
                for c, r in enumerate(rows):
                    if r is not None:
                        b = Best(r[0], -c, -len(built), built, r[2])
                        if best[c] is None or b > best[c]:
                            best[c] = b
        for c in range(1, cap + 1):
            if best[c - 1] is not None and (best[c] is None or best[c - 1] > best[c]):
                best[c] = best[c - 1]
        return best


def make_plan(projects: list[Project], weeks: float, costs: dict | None = None) -> dict:
    costs = costs or DEFAULT_COSTS
    pl = Planner(projects, costs)
    cap, top = round(weeks * 2), MAX_WEEKS * 2
    table = pl.table(top)
    best = table[cap]
    out = {"weeks": weeks, "feasible": best is not None}
    if best is None:
        need = next((c for c, b in enumerate(table) if b), None)
        out |= {"musts_need_weeks": need / 2 if need is not None else None, "hours": 0, "weeks_used": 0, "build": [],
                "controls": [], "alone": None, "more": None, "less": None, "musts_cost_hours": 0,
                "projects": [_waiting(pl, p, (), 0) | ({} if p.choice == "hold" else {
                    "why": "Not decided. The projects marked must go live do not fit."}) for p in projects]}
        return out

    built, left = best.built, cap + best.minus_cost
    rows = []
    for i, p in enumerate(projects):
        if i in best.live:
            cost, s = pl.way(p, built)
            rows.append(_row(p, "go", weeks=cost / 2, fixes=sorted(s)))
        else:
            rows.append(_waiting(pl, p, built, left))
    alone = pl.table(cap, allowed=())[cap]
    free = pl.table(cap, musts=False)[cap]
    out |= {"hours": best.hours, "weeks_used": -best.minus_cost / 2, "build": list(built), "projects": rows,
            "controls": [_control(pl, k, best, cap, costs) for k in SHARED],
            "alone": alone and {"hours": alone.hours, "weeks_used": -alone.minus_cost / 2,
                                "live": [projects[i].design.name for i in alone.live]},
            "more": _step(projects, table, best, range(cap + 1, top + 1)),
            "less": _step(projects, table, best, range(cap - 1, -1, -1)),
            "musts_cost_hours": free.hours - best.hours}
    return out


def _row(p: Project, decision: str, **more) -> dict:
    return {"id": p.id, "name": p.design.name, "hours": p.design.hours_returned_per_week, "choice": p.choice,
            "decision": decision, "weeks": None, "fixes": [], "why": "", **more}


def _waiting(pl: Planner, p: Project, built, left: int) -> dict:
    if p.choice == "hold":
        return _row(p, "hold", why="You put it on hold.")
    ways = [(sum(pl.build[f] for f in s if f in SHARED and f not in built) + sum(pl.adopt[f] for f in s), len(s),
             sorted(s)) for s in p.sets]
    if not ways:
        return _row(p, "wait", why="No safeguard on the list clears this design. It has to be drawn differently.")
    cost, _, s = min(ways)
    return _row(p, "wait", weeks=cost / 2, fixes=s, why=f"Needs {_weeks(cost)} more. {_weeks(left)} left.")


def _weeks(half: int) -> str:
    return f"{half / 2:g} week{'' if half == 2 else 's'}"


def _step(projects, table, best: Best, order) -> dict | None:
    for c in order:
        b = table[c]
        if b is None:
            return None
        if b.hours != best.hours:
            name = [p.design.name for p in projects]
            return {"weeks": c / 2, "hours": b.hours, "build": list(b.built),
                    "joins": [name[i] for i in b.live if i not in best.live],
                    "drops": [name[i] for i in best.live if i not in b.live]}
    return None


def _control(pl: Planner, k: str, best: Best, cap: int, costs: dict) -> dict:
    could = [p.design.name for p in pl.projects if p.choice != "hold" and any(k in s for s in p.sets)]
    row = {"id": k, "built": k in best.built, "could_use": could, "build_weeks": costs[k]["build"]}
    if not row["built"]:
        forced = pl.table(cap, needs=k)[cap] if could else None
        return row | {"hours_if_built": forced.hours if forced else None}
    users, only, alone, once = [], [], 0, pl.build[k]
    for i in best.live:
        p = pl.projects[i]
        cost, s = pl.way(p, best.built)
        if k not in s:
            continue
        users.append(p.design.name)
        other = pl.way(p, best.built, without=k)
        if other is None:
            only.append(p.design.name)
            once += cost
        else:
            alone += other[0] - sum(pl.adopt[f] for f in s if f != k)
            once += pl.adopt[k]
    return row | {"users": users, "only_way_for": only, "weeks_once": once / 2, "weeks_alone": alone / 2}
