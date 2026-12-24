"""Which work fits the people, the dates and the agreements, and is worth most.

Every combination of allowed work is ranked by worth. The first one that can be scheduled is the plan.
A schedule is an order of stages (table, build, check). Each stage takes the first free time of its role.
Amounts are whole tenths of a person-week, so nothing is lost to rounding.
"""
from dataclasses import dataclass, field
from datetime import date
from itertools import combinations

from .models import ROLE_NAMES, ROLES, WEEKS, Portfolio, Work
from .rules import cell_limit, findings, sources

MAX_ON_ONE_PIECE = 20  # two people of one role
BUDGET = 20_000  # stages tried for one combination
TOTAL_BUDGET = 30_000  # and for one plan, after which only the quick orders are tried
LONG = 104
PUT_IN = ("start", "later")
BUILD = ("data_engineer", "ai_engineer")
CHECK = ("analyst", "privacy")
# Placing a stage leaves less time for its role, and so can delay only the roles that come after it.
TOUCHED = {"table": lambda role: ROLES, "build": lambda role: (role, *CHECK), "check": lambda role: (role,)}


def money(k: int) -> str:
    return f"${k / 1000:.2f}m".replace("0m", "m") if k >= 1000 else f"${k}k"


def plural(n, word: str) -> str:
    return f"{n:g} {word}" + ("" if n == 1 else "s")


def names(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}" if items else ""


@dataclass
class Stage:
    role: str
    need: int
    after: list[tuple]
    gate: int
    last: int
    label: str
    shut: frozenset[int] = frozenset()  # weeks in which the data may not be used at all


@dataclass
class State:
    free: dict[str, list[int]]
    done: dict[tuple, tuple[int, int]] = field(default_factory=dict)  # stage -> first week, week after its last
    booked: list[tuple[str, int, int, str, tuple]] = field(default_factory=list)


class Planner:
    def __init__(self, p: Portfolio, horizon: int = WEEKS, extra: str | None = None):
        self.p, self.horizon = p, horizon
        self.found = [findings(w, p) for w in p.works]
        self.capacity = {}
        for r in ROLES:
            s = p.team.get(r)
            base = round(10 * (s.people - s.run)) if s else 0
            if r == extra:
                base += 10
            gone = [0] * horizon
            for a in p.away:
                if a.role == r:
                    for w in range(a.from_week - 1, min(a.to_week, horizon)):
                        gone[w] += round(10 * a.people)
            self.capacity[r] = [max(0, base - g) for g in gone]
        self.table = {t.id: t for t in p.tables}
        self.needs = [self._to_build(w) for w in p.works]
        self.effort = [{r: round(10 * w.effort.get(r, 0)) for r in ROLES} for w in p.works]
        self.budget = BUDGET
        self.total_budget = TOTAL_BUDGET
        self.unsure = False
        self.cores: list[int] = []
        self.memo: dict[int, list[tuple] | None] = {}

    def _to_build(self, w: Work) -> list[str]:
        order: list[str] = []

        def walk(t: str):
            for u in self.table[t].tables:
                walk(u)
            if t not in order and self.table[t].build_weeks > 0:
                order.append(t)
        for u in w.uses:
            walk(u.table)
        return order

    def upstream(self, t: str) -> set[str]:
        """Unbuilt tables that must be ready before this one, also through tables that already exist."""
        out = set()
        for u in self.table[t].tables:
            if self.table[u].build_weeks > 0:
                out.add(u)
            out |= self.upstream(u)
        return out

    def person_sources(self, t: str) -> tuple[set[str], set[str]]:
        """All agreements behind a table, and those of them about single people."""
        agreements, todo = set(), [t]
        while todo:
            table = self.table[todo.pop()]
            agreements |= set(table.agreements)
            todo += table.tables
        return agreements, {a.id for a in self.p.agreements if a.person_level and a.id in agreements}

    def table_gate(self, i: int, t: str) -> int:
        """Weeks before this table may be built for this work. Building it already uses the data and links it."""
        every, people = self.person_sources(t)
        return max((f.weeks for f in self.found[i] if f.level == "wait" and (
            f.rule == "purpose" and f.agreement in every
            or f.rule == "link" and f.agreement in people and len(people) > 1)), default=0)

    def shut(self, i: int, t: str | None = None) -> frozenset[int]:
        """Weeks after an agreement has ended and before its renewal can be there."""
        every = self.person_sources(t)[0] if t else None
        ends = {a.id: a.terms.ends for a in self.p.agreements}
        out: set[int] = set()
        for f in self.found[i]:
            if f.rule == "ends" and f.level == "wait" and (every is None or f.agreement in every):
                friday = 4
                out |= set(range(max(0, ((ends[f.agreement] - self.p.start).days - friday) // 7 + 1), f.weeks))
        return frozenset(out)

    def waits(self, i: int, holds: str) -> int:
        return max((f.weeks for f in self.found[i] if f.level == "wait" and f.holds == holds), default=0)

    def allowed(self, i: int) -> bool:
        return not any(f.level == "stop" for f in self.found[i])

    def empty(self) -> State:
        return State({r: list(c) for r, c in self.capacity.items()})

    def _fill(self, s: State, k: tuple, stage: Stage, start: int) -> tuple[int, int] | None:
        """Give the work what is free, week by week. Returns its first week and the week after its last."""
        need, first, free = stage.need, None, s.free[stage.role]
        if need == 0:
            return start, start
        for w in range(start, self.horizon):
            if w in stage.shut:
                continue
            got = min(free[w], MAX_ON_ONE_PIECE, need)
            if got:
                first = w if first is None else first
                free[w] -= got
                need -= got
                s.booked.append((stage.role, w, got, stage.label, k))
                if need == 0:
                    return first, w + 1
        return None

    def whole(self, s: State, i: int, ask_late: bool = False) -> State | None:
        """Place one piece of work from start to finish, whatever its date."""
        stages = self.stages(1 << i, dated=False)
        renew, gate = self.waits(i, "live"), self.waits(i, "build")
        for k, stage in stages.items():
            if ask_late:
                stage.shut = frozenset()
            if ask_late and k[0] in ("table", "build"):
                stage.gate = 0
            if ask_late and k[0] == "check":
                stage.gate = max((s.done[b][1] for b in stage.after), default=0) + max(gate, renew)
            if k not in s.done:
                s = self.put(s, k, stage)
                if s is None:
                    return None
        return s

    def stages(self, mask: int, dated: bool = True) -> dict[tuple, Stage] | None:
        """Tables, builds and checks of this work, each with the last week it may end. None when one cannot.

        The order of the result respects what waits for what."""
        works = [i for i in range(len(self.p.works)) if mask >> i & 1]
        out: dict[tuple, Stage] = {}
        for t in dict.fromkeys(t for i in works for t in self.needs[i]):
            out["table", t] = Stage("data_engineer", round(10 * self.table[t].build_weeks),
                                    [("table", u) for u in self.upstream(t)],
                                    min(self.table_gate(i, t) for i in works if t in self.needs[i]),
                                    self.horizon, self.table[t].name,
                                    frozenset.intersection(*(self.shut(i, t) for i in works if t in self.needs[i])))
        for i in works:
            e, name, due = self.effort[i], self.p.works[i].name, self.p.works[i].due_week if dated else self.horizon
            builds = [("build", i, r) for r in BUILD]
            for r in BUILD:
                out["build", i, r] = Stage(r, e[r], [("table", t) for t in self.needs[i]], self.waits(i, "build"),
                                           self.horizon, name, self.shut(i))
            for r in CHECK:
                out["check", i, r] = Stage(r, e[r], builds, 0, due, name, self.shut(i))
            if dated and self.waits(i, "live") > due:
                return None
        if dated:
            for s in reversed(out.values()):
                start = self._latest_start(s.role, s.last, s.need)
                if start < 0:
                    return None
                for b in s.after:
                    out[b].last = min(out[b].last, start)
        return out

    def _latest_start(self, role: str, end: int, need: int) -> int:
        """The last week this can begin and still end on time with the role all to itself. -1 when it cannot."""
        for w in range(min(end, self.horizon) - 1, -1, -1):
            if need <= 0:
                return w + 1
            need -= min(self.capacity[role][w], MAX_ON_ONE_PIECE)
        return 0 if need <= 0 and end >= 0 else -1

    def _overbooked(self, s: State, stages: dict[tuple, Stage], roles: tuple[str, ...] = ROLES) -> bool:
        """Proof that the open stages cannot all end in time: some stretch of weeks must hold more than is free."""
        ready: dict[tuple, int] = {}
        mine: dict[str, list[tuple[int, int, int]]] = {r: [] for r in ROLES}
        for k, stage in stages.items():
            if k in s.done:
                ready[k] = s.done[k][1]
                continue
            start = max([stage.gate, *(ready[b] for b in stage.after)])
            left, w, free = stage.need, start, s.free[stage.role]
            while left > 0 and w < stage.last:
                left -= min(free[w], MAX_ON_ONE_PIECE)
                w += 1
            if left > 0 or w > stage.last:
                return True
            ready[k] = w
            if stage.need:
                mine[stage.role].append((start, stage.last, stage.need))
        for role in roles:
            jobs, free = mine[role], s.free[role]
            total, each = [0], [0]
            for x in free:
                total.append(total[-1] + x)
                each.append(each[-1] + min(x, MAX_ON_ONE_PIECE))
            for a in {j[0] for j in jobs}:
                for b in {j[1] for j in jobs}:
                    if a >= b:
                        continue
                    room = total[b] - total[a]
                    for x, y, need in jobs:
                        if x >= b or y <= a:
                            continue
                        # What cannot be done before week a or after week b has to happen between them.
                        if x < a:
                            need -= each[a] - each[x]
                        if y > b:
                            need -= each[y] - each[b]
                        if need > 0:
                            room -= need
                            if room < 0:
                                return True
        return False

    def order(self, mask: int) -> list[tuple] | None:
        """An order of stages in which all of this work meets its dates, or None."""
        if mask in self.memo:
            return self.memo[mask]
        if any(core & mask == core for core in self.cores):
            return None
        stages, found, sure = self.stages(mask), None, True
        if stages is not None and not self._overbooked(self.empty(), stages):
            self.budget = BUDGET
            works = sorted({k[1] for k in stages if k[0] == "check"}, key=lambda i: self.p.works[i].due_week)
            found = self._by_work(self.empty(), works, stages)
            if found is None:
                self.budget = given = min(BUDGET, max(0, self.total_budget))
                found = self._search(self.empty(), stages, set())
                self.total_budget -= given - self.budget
                sure = self.budget > 0
        self.memo[mask] = found
        if found is None and sure:
            self.cores.append(mask)
        elif found is None:
            self.unsure = True
        return found

    def put(self, s: State, k: tuple, stage: Stage) -> State | None:
        """Give one stage the first free time after the stages it waits for. None when it ends too late."""
        start = max([stage.gate, *(s.done[b][1] for b in stage.after)])
        n = State({**s.free, stage.role: list(s.free[stage.role])}, {**s.done}, list(s.booked))
        got = self._fill(n, k, stage, start)
        if got is None or got[1] > stage.last:
            return None
        n.done[k] = got
        return n

    def _by_work(self, s: State, left: list[int], stages: dict[tuple, Stage]) -> list[tuple] | None:
        """The quick try: one whole piece of work after another. Most plans fit this way."""
        if not left:
            return []
        nexts = []
        for i in left:
            n, new = s, []
            for t in self.needs[i]:
                if ("table", t) not in s.done:
                    new.append(("table", t))
            new += [("build", i, r) for r in BUILD] + [("check", i, r) for r in CHECK]
            for k in new:
                self.budget -= 1
                n = n and self.put(n, k, stages[k])
            if n is None or self.budget <= 0:
                return None
            nexts.append((i, n, new))
        for i, n, new in nexts:
            rest = self._by_work(n, [j for j in left if j != i], stages)
            if rest is not None:
                return [*new, *rest]
        return None

    def _search(self, s: State, stages: dict[tuple, Stage], dead: set) -> list[tuple] | None:
        todo = [k for k in stages if k not in s.done]
        if not todo:
            return []
        open_ = [k for k in todo if all(b in s.done for b in stages[k].after)]
        nexts = []
        for k in sorted(open_, key=lambda k: (stages[k].last, -stages[k].need)):
            self.budget -= 1
            n = self.put(s, k, stages[k])
            # Later there is only less free time, so a stage that is too late now is too late in this whole branch.
            if n is None or self.budget <= 0:
                return None
            nexts.append((k, n))
        for k, n in nexts:
            rivals = any(stages[j].role == stages[k].role and stages[j].need for j in todo if j != k)
            if not stages[k].need or not rivals:
                nexts = [(k, n)]  # nobody competes with it, so its turn does not matter
                break
        for k, n in nexts:
            # Two states are the same when the open stages see the same free time and the same starting weeks.
            begins = tuple((j, max([stages[j].gate, *(n.done[b][1] for b in stages[j].after if b in n.done)]))
                           for j in todo if j != k)
            key = (begins, tuple(tuple(n.free[r]) for r in ROLES))
            if key in dead or self._overbooked(n, stages, TOUCHED[k[0]](stages[k].role)):
                continue
            rest = self._search(n, stages, dead)
            if rest is not None:
                return [k, *rest]
            dead.add(key)
        return None

    def prepare(self):
        alone = [i for i in range(len(self.p.works)) if self.allowed(i) and self.order(1 << i) is not None]
        self.fits_alone = set(alone)
        works, sets = self.p.works, []
        for n in range(len(alone) + 1):
            for c in combinations(alone, n):
                effort = sum(sum(self.effort[i].values()) for i in c)
                sets.append((-sum(works[i].worth for i in c), effort, sum(1 << i for i in c)))
        self.sets = sorted(sets)

    def best(self, must: int = 0) -> int | None:
        for _, _, mask in self.sets:
            if mask & must == must and self.order(mask) is not None:
                return mask
        return None

    def decode(self, order: list[tuple], stages: dict[tuple, Stage]) -> State | None:
        """Place stages in this order of priority, each as soon as what it waits for is placed."""
        s, left = self.empty(), list(order)
        while left:
            k = next(k for k in left if all(b in s.done for b in stages[k].after))
            left.remove(k)
            s = self.put(s, k, stages[k])
            if s is None:
                return None
        return s

    def arrange(self, mask: int) -> State:
        """The same work with its worth live sooner: swap stages for as long as that helps."""
        stages, order = self.stages(mask), self.order(mask)

        def cost(s: State) -> int:
            return sum(self.p.works[i].worth * self.live(s, i) for i in range(len(self.p.works)) if mask >> i & 1)
        best, tries, better = self.decode(order, stages), 600, True
        while better:
            better = False
            for a, b in combinations(range(len(order)), 2):
                if stages[order[a]].role != stages[order[b]].role or tries <= 0:
                    continue
                tries -= 1
                swapped = list(order)
                swapped[a], swapped[b] = swapped[b], swapped[a]
                s = self.decode(swapped, stages)
                if s and cost(s) < cost(best):
                    best, order, better = s, swapped, True
        for i in range(len(self.p.works)):
            if mask >> i & 1:
                self._pull_together(best, stages, [("build", i, r) for r in BUILD])
                self._pull_together(best, stages, [("check", i, r) for r in CHECK])
        return best

    def _pull_together(self, s: State, stages: dict[tuple, Stage], pair: list[tuple]):
        """Move both halves as late as their common end allows, so nobody begins weeks before the other half can."""
        pair = [k for k in pair if stages[k].need]
        end = max((s.done[k][1] for k in pair), default=0)
        for k in pair:
            stage = stages[k]
            free, left = s.free[stage.role], stage.need
            for b in [b for b in s.booked if b[4] == k]:
                s.booked.remove(b)
                free[b[1]] += b[2]
            used = []
            for w in range(end - 1, -1, -1):
                if w in stage.shut:
                    continue
                got = min(free[w], MAX_ON_ONE_PIECE, left)
                if got:
                    free[w] -= got
                    left -= got
                    used.append(w)
                    s.booked.append((stage.role, w, got, stage.label, k))
            s.done[k] = (min(used), max(used) + 1)

    def live(self, s: State, i: int) -> int:
        return max(1, self.waits(i, "live"), *(s.done["check", i, r][1] for r in CHECK))

    def bars(self, s: State, i: int) -> list[dict]:
        out = [{"kind": "wait", "from": 1, "to": n, "label": label} for n, label in
               ((self.waits(i, "live"), "Waiting for renewal"), (self.waits(i, "build"), "Waiting for approval")) if n]
        for t in self.needs[i]:
            first, end = s.done["table", t]
            out.append({"kind": "table", "from": first + 1, "to": end, "label": self.table[t].name})
        for kind, roles in (("build", BUILD), ("check", CHECK)):
            spans = [s.done[kind, i, r] for r in roles if self.effort[i][r]]
            if spans:
                out.append({"kind": kind, "from": min(x[0] for x in spans) + 1, "to": max(x[1] for x in spans),
                            "label": kind.capitalize()})
        return out

    def worth(self, mask: int) -> int:
        return sum(w.worth for i, w in enumerate(self.p.works) if mask >> i & 1)

    def ids(self, mask: int) -> list[str]:
        return [w.id for i, w in enumerate(self.p.works) if mask >> i & 1]

    def titles(self, mask: int) -> list[str]:
        return [w.name for i, w in enumerate(self.p.works) if mask >> i & 1]


def list_order(p: Portfolio) -> dict:
    """The usual way: running work first, then highest worth, with agreements read at the final review."""
    pl = Planner(p, LONG)
    order = sorted(range(len(p.works)), key=lambda i: (not p.works[i].running, -p.works[i].worth))
    s, on_time, total = pl.empty(), [], 0
    for i in order:
        n = pl.whole(s, i, ask_late=True)
        if n is None:
            continue
        s = n
        if pl.allowed(i) and pl.live(s, i) <= p.works[i].due_week:
            on_time.append(p.works[i].name)
            total += p.works[i].worth
    wasted = sum(got for _, week, got, _, k in s.booked if k[0] == "build" and week < WEEKS and not pl.allowed(k[1]))
    return {"on_time": len(on_time), "names": on_time, "total_k": total, "wasted_weeks": wasted / 10}


def _solve(p: Portfolio, extra: str | None = None) -> tuple[Planner, int, list[str], int]:
    pl = Planner(p, extra=extra)
    pl.prepare()
    warnings, must = [], 0
    for i, w in enumerate(p.works):
        if w.pinned and not pl.allowed(i):
            warnings.append(f"{w.name} was forced in, but an agreement stands in the way. It stays out.")
        elif w.pinned and i not in pl.fits_alone:
            warnings.append(f"{w.name} was forced in, but it misses its date even when it goes first. It stays out.")
        elif w.pinned:
            must |= 1 << i
    mask = pl.best(must)
    if mask is None:
        warnings.append(f"The work you forced in does not all fit: {names(pl.titles(must))} do not fit together. "
                        "The plan below ignores that wish.")
        must, mask = 0, pl.best()
    return pl, mask if mask is not None else 0, warnings, must


def plan(p: Portfolio) -> dict:
    pl, mask, warnings, must = _solve(p)
    works = p.works
    state = pl.arrange(mask)
    total = pl.worth(mask)
    long = Planner(p, LONG)
    decisions = []
    for i, w in enumerate(works):
        d = {"id": w.id, "name": w.name, "worth_k": w.worth, "running": w.running, "pinned": w.pinned,
             "due_week": w.due_week, "start_week": None, "live_week": None, "earliest_week": None, "swap": None,
             "bars": [], "findings": [f.dict() for f in pl.found[i]]}
        stops = [f for f in pl.found[i] if f.level == "stop"]
        waits = [f for f in pl.found[i] if f.level == "wait"]
        if stops:
            d |= {"status": "stop", "label": "Stop" if w.running else "Do not start",
                  "reason": f"{stops[0].text} ({stops[0].agreement_name})."}
        elif i not in pl.fits_alone:
            s = long.whole(long.empty(), i)
            early = long.live(s, i) if s else None
            d["earliest_week"] = early
            d["bars"] = [b for b in long.bars(s, i) if b["from"] <= WEEKS] if s else []
            when = f"Even if it goes first it is live in week {early}, and it is due in week {w.due_week}." if s \
                else "The team has nobody free for part of this work."
            wait = max((f.weeks for f in waits), default=0)
            d |= {"status": "late", "label": "Misses its date",
                  "reason": when + (f" {plural(wait, 'week')} of that is waiting for the data owner." if wait else "")}
        elif mask >> i & 1:
            d["bars"], d["live_week"] = pl.bars(state, i), pl.live(state, i)
            begin = min((b["from"] for b in d["bars"] if b["kind"] != "wait"), default=1)
            d["start_week"] = begin
            asks = f"Send the request to {names(sorted({f.owner for f in waits}))} today. " if waits else ""
            if begin == 1:
                d |= {"status": "start", "label": "Keep going" if w.running else "Start now"}
            else:
                d |= {"status": "later", "label": f"{'Resume' if w.running else 'Start'} in week {begin}"}
            d["reason"] = f"{asks}Live in week {d['live_week']}, due in week {w.due_week}."
        else:
            alt = pl.best(must | 1 << i)
            d |= {"status": "hold", "label": "Pause" if w.running else "Hold"}
            if alt is None:
                d["reason"] = "It does not fit beside the work you forced in."
            else:
                out, new = mask & ~alt, alt & ~mask
                cost = total - pl.worth(alt)
                d["swap"] = {"cost_k": cost, "out": pl.titles(out), "in": pl.titles(new)}
                price = f"the plan is worth {money(cost)} less" if cost else "the plan is worth the same"
                also = [x for x in pl.titles(new) if x != w.name]
                room = f", which makes room for {names(also)}" if also else ""
                d["reason"] = f"No room for it. Put it in and {names(pl.titles(out))} must go{room}: {price}."
        decisions.append(d)

    load, demand = [], {r: 0 for r in ROLES}
    for i in range(len(works)):
        for r in ROLES:
            demand[r] += pl.effort[i][r]
    demand["data_engineer"] += sum(round(10 * pl.table[t].build_weeks) for t in {t for n in pl.needs for t in n})
    for r in ROLES:
        weeks = []
        for w in range(WEEKS):
            jobs: dict[str, int] = {}
            for role, week, got, label, _ in state.booked:
                if role == r and week == w:
                    jobs[label] = jobs.get(label, 0) + got
            weeks.append({"free": pl.capacity[r][w] / 10, "used": sum(jobs.values()) / 10,
                          "jobs": [{"name": k, "people": v / 10} for k, v in jobs.items()]})
        load.append({"role": r, "name": ROLE_NAMES[r], "weeks": weeks, "listed": demand[r] / 10,
                     "available": sum(pl.capacity[r]) / 10, "planned": sum(x["used"] for x in weeks)})

    requests: dict[str, dict] = {}
    for d in decisions:
        if d["status"] in PUT_IN:
            for f in d["findings"]:
                r = requests.setdefault(f["agreement"], {"agreement": f["agreement"], "name": f["agreement_name"],
                                                         "owner": f["owner"], "answer_week": f["weeks"], "asks": []})
                r["asks"].append({"work": d["id"], "work_name": d["name"], "rule": f["rule"], "ask": f["ask"]})
    result = {"start": p.start.isoformat(), "total_k": total, "listed_k": sum(w.worth for w in works),
              "chosen": pl.ids(mask), "decisions": decisions, "load": load,
              "requests": list(requests.values()), "list_order": list_order(p), "warnings": warnings,
              "complete": not pl.unsure}
    result["note"] = note(result)
    return result


def hires(p: Portfolio, now: dict) -> list[dict]:
    """What one more person in each role would add to this plan, for the whole quarter."""
    out = []
    for r in ROLES:
        pl, mask, _, _ = _solve(p, extra=r)
        gain, chosen = max(0, pl.worth(mask) - now["total_k"]), pl.ids(mask)
        out.append({"role": r, "name": ROLE_NAMES[r], "gain_k": gain, "proven": not pl.unsure,
                    "adds": [w.name for w in p.works if gain and w.id in chosen and w.id not in now["chosen"]],
                    "drops": [w.name for w in p.works if gain and w.id not in chosen and w.id in now["chosen"]]})
    return out


def note(r: dict) -> str:
    """The decision in words a steering committee can act on. Built from the plan, never typed in."""
    d = r["decisions"]

    def lines(title: str, keep) -> list[str]:
        rows = [f"- {x['name']}: {x['label'].lower()}. {x['reason']}" for x in d if keep(x["status"])]
        return ["", title, *rows] if rows else []

    out = [f"AI work for the quarter starting {date.fromisoformat(r['start']):%B %-d, %Y}", "",
           (f"{plural(len(r['chosen']), 'piece')} of work out of {len(d)} can be live on time, "
            f"worth {money(r['total_k'])} of the {money(r['listed_k'])} on the list.")]
    out += lines("Going ahead", lambda s: s in PUT_IN)
    out += lines("Not this quarter", lambda s: s in ("hold", "late"))
    out += lines("Not allowed as designed", lambda s: s == "stop")
    if r["requests"]:
        out += ["", "Requests to send this week"]
        for q in r["requests"]:
            asks = "; ".join(dict.fromkeys(f"{a['ask']} ({a['work_name']})" for a in q["asks"]))
            out.append(f"- {q['owner']}: {asks}. Answer expected by the end of week {q['answer_week']}.")
    return "\n".join(out)


def compare(before: dict, after: dict) -> list[dict]:
    """What moved between two plans, and why."""
    old = {d["id"]: d for d in before["decisions"]}
    left = [d["name"] for d in after["decisions"]
            if d["id"] in old and old[d["id"]]["status"] in PUT_IN and d["status"] not in PUT_IN]
    out = []
    for d in after["decisions"]:
        o = old.get(d["id"])
        if o is None or (o["status"], o["live_week"]) == (d["status"], d["live_week"]):
            continue
        why = d["reason"]
        if d["status"] in PUT_IN and o["status"] in PUT_IN:
            why = f"Live in week {d['live_week']} instead of week {o['live_week']}."
        elif d["status"] in PUT_IN and d["pinned"] and not o["pinned"]:
            why = f"You forced it in. {why}"
        elif d["status"] in PUT_IN and o["status"] == "hold" and left:
            why = f"{names(left)} left the plan and freed the people. {why}"
        out.append({"id": d["id"], "name": d["name"], "before": o["status"], "after": d["status"],
                    "before_label": o["label"], "after_label": d["label"], "why": why})
    return sorted(out, key=lambda c: ((c["before"] in PUT_IN) == (c["after"] in PUT_IN), c["name"]))


def _variants(w: Work, p: Portfolio) -> list[tuple[str, str]]:
    a = p.assumptions
    data = [s.agreement for s in sources(w, p)]
    out = []
    if w.method == "train":
        label = f"Score with published rules instead of a trained model (loses {a.rules_value_lost}% of the value)"
        out.append(("rules", label))
    if w.host != "own":
        label = (f"Run a model inside our own cloud (+{plural(a.own_model_ai_weeks, 'AI engineer week')}, "
                 f"+{plural(a.own_model_data_weeks, 'data engineer week')})")
        out.append(("own", label))
    if not w.human_review:
        out.append(("review", f"Have a person confirm each result (+{plural(a.review_analyst_weeks, 'clinical analyst week')})"))
    limit = max((cell_limit(x) for x in data), default=1)
    if w.smallest_cell is not None and w.smallest_cell < limit:
        out.append(("cell", f"Hide every count under {limit}"))
    tables = {t.id: t.name for t in p.tables}
    for u in w.uses:
        if u.share_lost is not None and len(w.uses) > 1:
            out.append((f"drop:{u.table}", f"Leave out {tables[u.table]} (loses {u.share_lost}% of the value)"))
    return out


def _change(w: Work, p: Portfolio, codes: tuple[tuple[str, str], ...]) -> Work | None:
    a, n = p.assumptions, w.model_copy(deep=True)
    value = float(n.value_k)

    def more(role, weeks):
        n.effort[role] = n.effort.get(role, 0) + weeks
    for code, label in codes:
        if code == "rules":
            n.method, value = "rules", value * (100 - a.rules_value_lost) / 100
        elif code == "own":
            n.host = "own"
            more("ai_engineer", a.own_model_ai_weeks)
            more("data_engineer", a.own_model_data_weeks)
        elif code == "review":
            n.human_review = True
            more("analyst", a.review_analyst_weeks)
        elif code == "cell":
            n.smallest_cell = max(cell_limit(s.agreement) for s in sources(w, p))
        else:
            table = code.split(":", 1)[1]
            value *= (100 - next(u.share_lost for u in n.uses if u.table == table)) / 100
            n.uses = [u for u in n.uses if u.table != table]
        n.changes = [*n.changes, label][-12:]
    n.value_k = round(value)
    return n if n.uses else None


def ways(p: Portfolio, work_id: str) -> list[dict]:
    """The smallest changes to the design that clear what stands in the way, each with the plan it leads to."""
    index = next(i for i, w in enumerate(p.works) if w.id == work_id)
    w = p.works[index]
    base, base_mask, _, _ = _solve(p)
    options = _variants(w, p)[:6]
    # Two aims: nothing forbidden, and nothing left to wait for.
    minimal: dict[str, list[set]] = {"allowed": [], "no_wait": []}
    kept: list[tuple[tuple, Portfolio]] = []
    for n in range(len(options) + 1):
        for c in combinations(options, n):
            codes = {x[0] for x in c}
            new = _change(w, p, c)
            if new is None:
                continue
            q = p.model_copy(update={"works": [new if x.id == work_id else x for x in p.works]})
            found = findings(new, q)
            if any(f.level == "stop" for f in found):
                continue
            reached = ["allowed"] + ([] if any(f.level == "wait" for f in found) else ["no_wait"])
            fresh = [g for g in reached if not any(m <= codes for m in minimal[g])]
            for g in fresh:
                minimal[g].append(codes)
            if fresh and c:
                kept.append((c, q))
    out = []
    for c, q in kept[:6]:
        pl, mask, _, _ = _solve(q)
        inside = bool(mask >> index & 1)
        live = pl.live(pl.arrange(mask), index) if inside else None
        status = "start" if inside else "hold" if index in pl.fits_alone else "late"
        waits = [f for f in pl.found[index] if f.level == "wait"]
        out.append({"changes": [x[0] for x in c], "labels": [x[1] for x in c],
                    "work": q.works[index].model_dump(mode="json"), "status": status, "live_week": live,
                    "total_k": pl.worth(mask), "gain_k": pl.worth(mask) - base.worth(base_mask),
                    "out": base.titles(base_mask & ~mask & ~(1 << index)),
                    "asks": [f"{f.owner}: {f.ask}" for f in waits]})
    return sorted(out, key=lambda o: (-o["total_k"], len(o["changes"])))
