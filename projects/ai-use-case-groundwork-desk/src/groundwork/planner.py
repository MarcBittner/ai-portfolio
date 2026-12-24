"""Which requests can be promised, in what order the groundwork runs, and what each other choice would cost.

Requests share groundwork, so ranking them one by one gives the wrong answer. The search hands requests to the
team in every useful order and keeps the best. Values are whole units of dollars x 52 so that ties are exact.
"""
import bisect
from dataclasses import dataclass, field
from functools import cache

from .model import TO_USE, YEAR, Request, Workbook

MAX_STEPS = 12_000
LEVER_WEEKS = 4


@dataclass(frozen=True)
class Job:
    key: str
    name: str
    role: str | None  # None: calendar time only, such as waiting for a signature
    weeks: int
    after: tuple[str, ...]
    kind: str  # groundwork, wait, build or review


@dataclass
class Solution:
    units: int = 0
    ends: dict[str, int] = field(default_factory=dict)
    order: tuple[str, ...] = ()
    placed: dict[str, tuple[int, int, int]] = field(default_factory=dict)
    steps: int = 0
    complete: bool = True


class Calendar:
    """Each person does one job at a time. A job goes to whoever can start it first, also in an earlier gap."""

    def __init__(self, people: dict[str, int]):
        self.busy = {role: [[] for _ in range(n)] for role, n in people.items()}
        self.placed: dict[str, tuple[int, int, int]] = {}

    def place(self, job: Job) -> bool:
        start = max((self.placed[a][1] for a in job.after), default=0)
        person = -1
        if job.role is not None:
            options = []
            for i, spans in enumerate(self.busy[job.role]):
                at = start
                for s, e in spans:
                    if s - at >= job.weeks:
                        break
                    at = max(at, e)
                options.append((at, i))
            if not options:
                return False
            start, person = min(options)
            bisect.insort(self.busy[job.role][person], (start, start + job.weeks))
        self.placed[job.key] = (start, start + job.weeks, person)
        return True

    def remove(self, job: Job) -> None:
        start, end, person = self.placed.pop(job.key)
        if job.role is not None:
            self.busy[job.role][person].remove((start, end))

    def state(self) -> tuple:
        return tuple(tuple(sorted(tuple(s) for s in lanes)) for lanes in self.busy.values())


class Desk:
    def __init__(self, wb: Workbook, extra: dict[str, int] | None = None, faster: str = "", keep: str = "",
                 stretch: int = 0):
        self.wb, self.stretch = wb, stretch or (wb.settings.overrun_percent if wb.settings.cautious else 0)
        self.people = {r.role: r.people + (extra or {}).get(r.role, 0) for r in wb.team}
        self.by_id: dict[str, Request] = {r.id: r for r in wb.requests}
        self.requests = [r.id for r in wb.requests]
        self.deals = {a.id: a for a in wb.agreements}
        self.jobs: dict[str, Job] = {}
        for g in wb.groundwork:
            self._add(Job(g.id, g.name, g.role, g.weeks, tuple(g.after), "groundwork"))
        self.kept = [g.id for g in wb.groundwork if g.in_progress and (g.keep or g.id == keep)]
        self.chains: dict[str, list[Job]] = {}
        self.blocks: dict[str, tuple[str, str]] = {}
        for r in wb.requests:
            self._chain(r, faster)

    def _add(self, job: Job) -> None:
        if self.stretch:
            job = Job(job.key, job.name, job.role, -(-job.weeks * (100 + self.stretch) // 100), job.after, job.kind)
        self.jobs[job.key] = job

    def _chain(self, r: Request, faster: str) -> None:
        before = list(r.groundwork)
        for need in r.data:
            status, weeks = self.permission(need.agreement, need.use)
            if status == "prohibited":
                self.blocks[r.id] = (need.agreement, need.use)
            key = f"wait:{need.agreement}:{need.use}"
            if key == faster:
                weeks = max(0, weeks - LEVER_WEEKS)
            if weeks:
                name = f"{self.deals[need.agreement].name}: approval to {TO_USE[need.use]}"
                self._add(Job(key, name, None, weeks, (), "wait"))
                before.append(key)
        steps = [("build", s.role, s.weeks) for s in r.build]
        if r.care_decision:
            steps.append(("review", self.wb.settings.review_role, self.wb.settings.review_weeks))
        for n, (kind, role, weeks) in enumerate(steps):
            key = f"{r.id}:{n}"
            name = f"{r.name}: " + ("clinician review and bias check" if kind == "review" else f"build ({role})")
            self._add(Job(key, name, role, weeks, tuple(before), kind))
            before = [key]
        self.chains[r.id] = self.closure([before[0]])

    def permission(self, deal: str, use: str) -> tuple[str, int]:
        answer = self.deals[deal].answers.get(use)
        if answer is None or answer.status == "not_mentioned":
            return "not_mentioned", self.wb.settings.amendment_weeks
        # An approval with no stated turnaround is planned like an amendment, not like a yes.
        return answer.status, (answer.weeks or self.wb.settings.amendment_weeks) if answer.status == "approval" else 0

    def closure(self, keys: list[str]) -> list[Job]:
        """Everything these jobs rest on, in an order that can be worked, longest remaining path first."""
        need, todo = set(), list(keys)
        while todo:
            if (k := todo.pop()) not in need:
                need.add(k)
                todo += self.jobs[k].after

        @cache
        def tail(k: str) -> int:
            return self.jobs[k].weeks + max((tail(n) for n in need if k in self.jobs[n].after), default=0)

        order: list[Job] = []
        done: set[str] = set()
        while len(order) < len(need):
            ready = [k for k in need if k not in done and done.issuperset(self.jobs[k].after)]
            pick = min(ready, key=lambda k: (-tail(k), k))
            done.add(pick)
            order.append(self.jobs[pick])
        return order

    def shared(self, rid: str) -> set[str]:
        return {j.key for j in self.chains[rid] if j.kind == "groundwork"}

    def longest_path(self, rid: str) -> list[Job]:
        end: dict[str, int] = {}
        for j in self.chains[rid]:
            end[j.key] = j.weeks + max((end[a] for a in j.after), default=0)
        path = [self.chains[rid][-1]]
        while path[-1].after:
            path.append(self.jobs[max(path[-1].after, key=lambda k: end[k])])
        return path[::-1]

    def deadline(self, rid: str) -> int:
        return min(self.wb.settings.horizon, self.by_id[rid].needed_by or YEAR)

    def worth(self, rid: str, end: int) -> int:
        r = self.by_id[rid]
        return r.monthly_value * 12 * max(0, YEAR - end) + r.contract_value * YEAR

    def _calendar(self) -> Calendar | None:
        cal = Calendar(self.people)
        for job in self.closure(self.kept):
            if not cal.place(job):
                return None
        return cal

    def _put(self, cal: Calendar, rid: str) -> tuple[list[Job], int | None]:
        added = []
        for job in self.chains[rid]:
            if job.key not in cal.placed:
                if not cal.place(job):
                    return added, None
                added.append(job)
        return added, cal.placed[self.chains[rid][-1].key][1]

    def replay(self, order) -> dict[str, int | None]:
        cal = self._calendar()
        return {rid: self._put(cal, rid)[1] if cal else None for rid in order}

    def solve(self, must: frozenset[str] = frozenset(), only: frozenset[str] | None = None) -> Solution | None:
        pool = []
        for rid in self.requests:
            if rid in self.blocks or (only is not None and rid not in only):
                continue
            if self.by_id[rid].choice == "out" and rid not in must:
                continue
            soonest = sum(j.weeks for j in self.longest_path(rid))
            if soonest <= self.deadline(rid) and all(j.role is None or self.people[j.role] for j in self.chains[rid]):
                pool.append((self.worth(rid, soonest), rid))
        cal = self._calendar()
        if cal is None or not must <= {rid for _, rid in pool}:
            return None
        pool.sort(key=lambda x: (x[1] not in must, -x[0], x[1]))
        best: list[Solution | None] = [None]
        seen: set = set()
        steps = 0

        def go(chosen: tuple[str, ...], units: int, ends: dict[str, int]) -> None:
            nonlocal steps
            if must <= ends.keys() and (best[0] is None or units > best[0].units):
                best[0] = Solution(units, dict(ends), chosen, dict(cal.placed))
            rest = [(w, r) for w, r in pool if r not in ends]
            if best[0] is not None and units + sum(w for w, _ in rest) <= best[0].units:
                return
            mark = (frozenset(ends.items()), cal.state())
            if mark in seen:
                return
            seen.add(mark)
            for _, rid in rest:
                if steps >= MAX_STEPS:
                    return
                steps += 1
                added, end = self._put(cal, rid)
                if end is not None and end <= self.deadline(rid):
                    go((*chosen, rid), units + self.worth(rid, end), {**ends, rid: end})
                for job in reversed(added):
                    cal.remove(job)

        go((), 0, {})
        if best[0]:
            best[0].steps, best[0].complete = steps, steps < MAX_STEPS
        return best[0]


def dollars(units: int) -> int:
    return round(units / YEAR)


def difference(base: Solution, other: Solution) -> dict:
    return {"drops": [r for r in base.ends if r not in other.ends], "adds": [r for r in other.ends if r not in base.ends],
            "slips": [{"id": r, "weeks": other.ends[r] - e} for r, e in base.ends.items()
                      if other.ends.get(r, e) > e]}


def biggest_first(wb: Workbook) -> dict:
    """What happens when requests start in order of size, whether or not their data and permissions are ready."""
    desk = Desk(wb)
    order = sorted((r.id for r in wb.requests if r.choice != "out"), key=lambda i: -desk.worth(i, 0))
    ends = {i: e for i, e in desk.replay(order).items()
            if e is not None and e <= desk.deadline(i) and i not in desk.blocks}
    return {"finished": list(ends), "value": dollars(sum(desk.worth(i, e) for i, e in ends.items())), "first": order[:1]}


def plan(wb: Workbook) -> dict:
    desk = Desk(wb)
    pins = frozenset(r.id for r in wb.requests if r.choice == "pin")
    possible = frozenset(p for p in pins if p not in desk.blocks)
    advice = desk.solve() or Solution()
    chosen = desk.solve(possible) if possible else advice
    conflict = ""
    if blocked := pins - possible:
        conflict = f"{names(desk, blocked)} cannot be promised: the agreement forbids it. "
    if chosen is None:
        conflict += f"{names(desk, possible)} cannot {'all ' if len(possible) > 1 else ''}be ready in time with this team."
        conflict += " The plan below leaves that promise out."
        chosen, possible = advice, frozenset()

    stretched = Desk(wb, stretch=wb.settings.overrun_percent).replay(chosen.order)
    complete = [advice.complete, chosen.complete]
    rows = []
    for r in wb.requests:
        row = {"id": r.id, "earliest": sum(j.weeks for j in desk.longest_path(r.id)), "deadline": desk.deadline(r.id),
               "finish": chosen.ends.get(r.id),
               "jobs": [{"key": j.key, "name": j.name, "role": j.role, "weeks": j.weeks} for j in desk.chains[r.id]],
               "firm": False, "cost": None, "drops": [], "slips": [], "late_finish": None}
        if r.id in chosen.ends:
            late = stretched[r.id]
            row |= {"verdict": "promise", "firm": late is not None and late <= row["deadline"], "late_finish": late}
            shared = [i for i in chosen.ends if i != r.id and desk.shared(i) & desk.shared(r.id)]
            row["why"] = (f"Shares groundwork with {names(desk, shared)}." if shared
                          else "Fits beside the other promises.")
        else:
            row |= refusal(desk, r, chosen, possible, complete)
        rows.append(row)

    needed = {j.key for i in chosen.ends for j in desk.chains[i]}
    return {
        "value": dollars(chosen.units), "advice_value": dollars(advice.units), "pin_conflict": conflict.strip(),
        "requests": rows, "schedule": schedule(desk, chosen, needed), "in_progress": running(wb, chosen, possible, needed),
        "levers": levers(wb, chosen, possible), "baseline": biggest_first(wb), "load": load(desk, chosen),
        "complete": all(complete), "steps": chosen.steps,
    }


def names(desk: Desk, ids) -> str:
    listed = [desk.by_id[i].name for i in desk.requests if i in ids]
    return " and ".join([", ".join(listed[:-1]), listed[-1]] if len(listed) > 1 else listed)


def refusal(desk: Desk, r: Request, chosen: Solution, pins: frozenset[str], complete: list[bool]) -> dict:
    weeks = desk.deadline(r.id)
    if r.choice == "out":
        return {"verdict": "out", "why": "You ruled it out."}
    if r.id in desk.blocks:
        deal, use = desk.blocks[r.id]
        return {"verdict": "blocked", "why": f"The {desk.deals[deal].name} agreement does not let the team "
                                             f"{TO_USE[use]}. More people would not change that."}
    if empty := [j.role for j in desk.chains[r.id] if j.role is not None and not desk.people[j.role]]:
        return {"verdict": "no_people", "why": f"Nobody on the team is a {empty[0]}."}
    path = desk.longest_path(r.id)
    soonest = sum(j.weeks for j in path)
    if soonest > weeks:
        longest = max(path, key=lambda j: j.weeks)
        return {"verdict": "too_late", "why": f"Even with unlimited people it is ready in week {soonest}, and it is needed "
                                              f"by week {weeks}. The longest step is {longest.name}, {longest.weeks} weeks."}
    alone = desk.solve(frozenset([r.id]), only=frozenset([r.id]))
    if alone is None:
        end = desk.replay([r.id])[r.id]
        return {"verdict": "too_big", "why": f"Even as the only request, this team needs until week {end}. "
                                             f"It is needed by week {weeks}."}
    other = desk.solve(pins | {r.id})
    if other is None:
        return {"verdict": "displaced", "why": "It does not fit beside the requests you pinned."}
    complete.append(other.complete)
    change = difference(chosen, other)
    cost = max(0, dollars(chosen.units - other.units))
    out = f"{names(desk, change['drops'])} would drop out" if change["drops"] else "others would finish later"
    return {"verdict": "displaced", "cost": cost, "drops": change["drops"], "slips": change["slips"],
            "why": f"It could be ready by week {other.ends[r.id]}, but {out}."}


def running(wb: Workbook, chosen: Solution, pins: frozenset[str], needed: set[str]) -> list[dict]:
    out = []
    for g in wb.groundwork:
        if not g.in_progress:
            continue
        row = {"id": g.id, "name": g.name, "role": g.role, "weeks": g.weeks, "keep": g.keep, "needed": g.id in needed,
               "cost": 0, "drops": [], "slips": []}
        if not g.keep and g.id not in needed:
            other = Desk(wb, keep=g.id).solve(pins) or Solution()
            change = difference(chosen, other)
            row |= {"cost": dollars(chosen.units - other.units), "drops": change["drops"], "slips": change["slips"]}
        out.append(row)
    return out


def levers(wb: Workbook, chosen: Solution, pins: frozenset[str]) -> list[dict]:
    options = [(f"role:{r.role}", f"One more {r.role}", Desk(wb, extra={r.role: 1}), r.weekly_cost * wb.settings.horizon)
               for r in wb.team]
    waits = {j.key: j.name for r in wb.requests if r.choice != "out" for j in Desk(wb).chains[r.id] if j.kind == "wait"}
    options += [(k, f"{n}, {LEVER_WEEKS} weeks sooner", Desk(wb, faster=k), 0) for k, n in waits.items()]
    out = []
    for key, name, desk, cost in options:
        other = desk.solve(pins) or chosen
        gain = max(0, dollars(other.units - chosen.units))
        change = difference(chosen, other)
        out.append({"key": key, "name": name, "gain": gain, "spend": cost, "net": gain - cost, "adds": change["adds"],
                    "drops": change["drops"]})
    return sorted(out, key=lambda x: (-x["net"], x["name"]))


def schedule(desk: Desk, chosen: Solution, needed: set[str]) -> list[dict]:
    out = []
    for key, (start, end, person) in chosen.placed.items():
        j = desk.jobs[key]
        users = [i for i in chosen.ends if key in {c.key for c in desk.chains[i]}]
        out.append({"key": key, "name": j.name, "role": j.role, "person": person + 1, "start": start, "end": end,
                    "kind": j.kind, "for": users, "kept": key not in needed})
    return sorted(out, key=lambda j: (j["start"], j["end"], j["key"]))


def load(desk: Desk, chosen: Solution) -> list[dict]:
    weeks = desk.wb.settings.horizon
    used = {r: 0 for r in desk.people}
    for key, (start, end, _) in chosen.placed.items():
        if (role := desk.jobs[key].role) is not None:
            used[role] += min(end, weeks) - min(start, weeks)
    return [{"role": r, "used": used[r], "available": n * weeks} for r, n in desk.people.items()]
