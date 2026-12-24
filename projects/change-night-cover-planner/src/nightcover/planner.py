"""Which change goes on which night, so that somebody on call can always bring the system back."""
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta

from pydantic import BaseModel

from .models import Change, Drill, OnCall, System, Week

RESTORE_DAYS, RUNBOOK_DAYS = 90, 180
DRILL_HOURS, DRILL_FROM = 4, 2
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
THIS_WEEK, NEXT_WEEK, LATER, TOO_LATE = 100, 30, 10, 50
SEARCH, QUICK_SEARCH = 150_000, 12_000


class NightView(BaseModel):
    night: int
    undo: list[str] = []
    against: list[str] = []


class ChangeView(BaseModel):
    night: int | None = None
    doer: str | None = None
    undo: list[str] = []
    late: int = 0
    due_this_week: bool = False
    short: str = ""
    broken: list[str] = []
    nights: list[NightView] = []


class PersonView(BaseModel):
    id: str
    used: int
    hours: int
    on_call: list[int]
    works: list[int]


class DrillView(BaseModel):
    problem: str = ""


class Alone(BaseModel):
    system: str
    person: str


class Plan(BaseModel):
    changes: dict[str, ChangeView]
    people: list[PersonView]
    cover: dict[str, list[list[str]]]
    alone: list[Alone]
    away: list[list]
    drills: list[DrillView]
    missed: list[str]
    uncovered: list[str]
    points: float
    complete: bool


class Move(BaseModel):
    kind: str
    gains: list[str] = []
    loses: list[str] = []
    misses: list[str] = []
    points: float = 0
    system: str = ""
    learner: str = ""
    teacher: str = ""
    nights: list[int] = []
    why: str = ""


def names(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}" if items else "nobody"


@dataclass
class Slot:
    night: int
    doer: str
    points: float


@dataclass
class State:
    """What the changes placed so far use up."""
    placed: dict[str, Slot] = field(default_factory=dict)
    left: dict[str, int] = field(default_factory=dict)
    works: dict[str, list[int]] = field(default_factory=dict)
    busy: dict[int, list[str]] = field(default_factory=dict)


class Planner:
    def __init__(self, w: Week, effort: int = SEARCH):
        self.w, self.effort = w, effort
        self.people = {p.id: p for p in w.people}
        self.systems = {s.id: s for s in w.systems}
        self.changes = {c.id: c for c in w.changes}
        self.left = {p.id: p.hours for p in w.people}
        self.drills = [self.try_drill(d) for d in w.drills]
        good = [d for d, v in zip(w.drills, self.drills, strict=True) if not v.problem]
        self.learned = {(d.system, d.learner) for d in good}
        self.drilled = {d.system for d in good}
        self.cover = {s.id: [[p for p in self.on_call(n) if not self.cannot(s, p, n)] for n in range(7)] for s in w.systems}
        self.fixed = {c.id: self.static(c) for c in w.changes}

    def name(self, pid: str) -> str:
        return self.people[pid].name

    def day(self, night: int) -> date:
        return self.w.monday + timedelta(days=night)

    def try_drill(self, d: Drill) -> DrillView:
        s, teacher, learner = self.systems[d.system], self.people[d.teacher], self.people[d.learner]
        if s.skills.get(d.teacher, 0) < 2:
            return DrillView(problem=f"{teacher.name} cannot bring {s.name} back alone, so cannot lead the drill.")
        if d.teacher == d.learner:
            return DrillView(problem="A drill needs two people.")
        if not {0, 1} - set(teacher.off) - set(learner.off):
            return DrillView(problem=f"{teacher.name} and {learner.name} are not both there on Monday or Tuesday.")
        for p in (teacher, learner):
            if self.left[p.id] < DRILL_HOURS:
                return DrillView(problem=f"{p.name} has no {DRILL_HOURS} hours left.")
        for p in (teacher, learner):
            self.left[p.id] -= DRILL_HOURS
        return DrillView()

    # who can bring a system back

    def on_call(self, night: int) -> list[str]:
        o = self.w.oncall[night]
        return [p for p in dict.fromkeys((o.first, o.second)) if night not in self.people[p].off]

    def fresh(self, tested: date | None, system: str, night: int, days: int) -> bool:
        if system in self.drilled and night >= DRILL_FROM:
            return True
        return tested is not None and 0 <= (self.day(night) - tested).days <= days

    def cannot(self, s: System, pid: str, night: int) -> str:
        """Why this person could not bring the system back that night, or nothing."""
        level = s.skills.get(pid, 0)
        if (s.id, pid) in self.learned and night >= DRILL_FROM:
            level = max(level, 1)
        if level == 2 or level == 1 and self.fresh(s.runbook_tested, s.id, night, RUNBOOK_DAYS):
            return ""
        if level == 1:
            return f"{self.name(pid)} needs the runbook, which nobody has tried in the last {RUNBOOK_DAYS} days"
        return f"{self.name(pid)} does not know it"

    # rules that do not depend on the other changes

    def static(self, c: Change) -> list[list[str]]:
        s, out = self.systems[c.system], []
        for n in range(7):
            why = []
            if n not in s.nights:
                why.append(f"Outside the change window of {s.name}.")
            if n in self.w.frozen:
                why.append("Change freeze.")
            if not self.fresh(s.restore_tested, s.id, n, RESTORE_DAYS):
                why.append(f"No restore of {s.name} was tested in the last {RESTORE_DAYS} days.")
            if not self.cover[s.id][n]:
                on = self.on_call(n)
                if not on:
                    why.append("Everyone on call is away.")
                else:
                    who = names([self.name(p) for p in on])
                    detail = "; ".join(self.cannot(s, p, n) for p in on)
                    why.append(f"{who} {'is' if len(on) == 1 else 'are'} on call and could not bring {s.name} back: {detail}.")
            able = [p for p in self.people if s.skills.get(p, 0) == 2]
            if not able:
                why.append(f"Nobody in the team can change {s.name} alone.")
            elif all(n in self.people[p].off for p in able):
                why.append(f"{names([self.name(p) for p in able])} {'is' if len(able) == 1 else 'are'} away, "
                           f"and nobody else can change {s.name}.")
            out.append(why)
        return out

    # rules between changes

    def clash(self, c: Change, night: int, st: State) -> str:
        s = self.systems[c.system]
        if s.customers and st.busy.get(night):
            return f"\"{self.changes[st.busy[night][0]].title}\" already touches customers that night. Only one a night, so that a fault has one cause."
        if c.after:
            before = st.placed.get(c.after)
            title = self.changes[c.after].title
            if not before:
                return f"It has to follow \"{title}\", which does not go this week."
            if before.night >= night:
                return f"It has to follow \"{title}\" on a later night."
        return ""

    def blocked(self, c: Change, pid: str, night: int, st: State) -> str:
        if st.left[pid] < c.hours:
            return f"{self.name(pid)} has {max(0, st.left[pid])} of the {c.hours} hours it takes"
        if any(abs(n - night) < 2 for n in st.works[pid]):
            return f"{self.name(pid)} already works that night or the one next to it"
        return ""

    def doers(self, c: Change, night: int) -> list[str]:
        s = self.systems[c.system]
        return [p for p in self.people if s.skills.get(p, 0) == 2 and night not in self.people[p].off]

    def urgent(self, c: Change) -> bool:
        """Due this week, or due next week before the system has another open night."""
        if c.due is None or c.due > self.day(13):
            return False
        return c.due <= self.day(6) or not any(self.day(7 + n) <= c.due for n in self.systems[c.system].nights)

    def points(self, c: Change, night: int) -> float:
        if c.due is None:
            base = LATER
        elif c.due < self.day(night):
            base = TOO_LATE
        elif self.urgent(c):
            base = THIS_WEEK
        else:
            base = NEXT_WEEK if c.due <= self.day(13) else LATER
        return base - night / 100

    # the search

    def order(self) -> list[Change]:
        """Most urgent first, but never before the change it has to follow."""
        todo = sorted((c for c in self.w.changes if c.pin is None),
                      key=lambda c: (-self.worth(c), c.due or date.max, len([x for x in self.fixed[c.id] if not x])))
        out: list[Change] = []
        free = {c.id for c in todo}
        while todo:
            c = next(c for c in todo if c.after not in free)
            out.append(c)
            free.discard(c.id)
            todo.remove(c)
        return out

    def worth(self, c: Change) -> float:
        return max((self.points(c, n) for n in range(7) if not self.fixed[c.id][n]), default=0)

    def put(self, st: State, c: Change, slot: Slot):
        st.placed[c.id] = slot
        if slot.doer:
            st.left[slot.doer] -= c.hours
            st.works[slot.doer].append(slot.night)
        if self.systems[c.system].customers:
            st.busy.setdefault(slot.night, []).append(c.id)

    def take(self, st: State, c: Change):
        slot = st.placed.pop(c.id)
        if slot.doer:
            st.left[slot.doer] += c.hours
            st.works[slot.doer].remove(slot.night)
        if self.systems[c.system].customers:
            st.busy[slot.night].remove(c.id)

    def solve(self) -> tuple[State, bool]:
        st = State(left=dict(self.left), works={p: [] for p in self.people})
        for c in self.w.changes:
            if c.pin is not None and c.pin >= 0:
                able = sorted(self.doers(c, c.pin), key=lambda p: (bool(self.blocked(c, p, c.pin, st)), -st.left[p]))
                self.put(st, c, Slot(c.pin, able[0] if able else "", self.points(c, c.pin)))
        todo = self.order()
        options = {c.id: sorted((Slot(n, p, self.points(c, n)) for n in range(7) if not self.fixed[c.id][n]
                                 for p in self.doers(c, n)), key=lambda s: -s.points) for c in todo}
        rest = [0.0] * (len(todo) + 1)
        for i in range(len(todo) - 1, -1, -1):
            rest[i] = rest[i + 1] + (options[todo[i].id][0].points if options[todo[i].id] else 0)
        best, best_points, tried = dict(st.placed), -1.0, 0

        def visit(i: int, got: float):
            nonlocal best, best_points, tried
            if i == len(todo):
                if got > best_points + 1e-6:
                    best, best_points = dict(st.placed), got
                return
            c = todo[i]
            for o in sorted(options[c.id], key=lambda o: (-o.points, -st.left[o.doer])):
                tried += 1
                # Half a point is less than any deadline is worth: do not search on for an earlier night only.
                if tried > self.effort or got + rest[i] <= best_points + 0.5:
                    return
                if self.clash(c, o.night, st) or self.blocked(c, o.doer, o.night, st):
                    continue
                self.put(st, c, o)
                visit(i + 1, got + o.points)
                self.take(st, c)
            if got + rest[i + 1] > best_points + 0.5:
                visit(i + 1, got)

        visit(0, 0)
        done = State(left=dict(self.left), works={p: [] for p in self.people})
        for cid, slot in best.items():
            self.put(done, self.changes[cid], slot)
        return done, tried <= self.effort

    # the answer

    def reasons(self, c: Change, night: int, st: State) -> list[str]:
        """Everything against this night, given where the other changes went."""
        why = list(self.fixed[c.id][night])
        if clash := self.clash(c, night, st):
            why.append(clash)
        able = self.doers(c, night)
        stuck = [self.blocked(c, p, night, st) for p in able]
        if able and all(stuck):
            why.append("; ".join(stuck) + ".")
        return why

    def view(self) -> Plan:
        st, complete = self.solve()
        out = {}
        for c in self.w.changes:
            slot = st.placed.get(c.id)
            if slot:
                self.take(st, c)
            nights = [NightView(night=n, undo=self.cover[c.system][n], against=self.reasons(c, n, st)) for n in range(7)]
            if slot:
                self.put(st, c, slot)
            v = ChangeView(nights=nights, due_this_week=self.urgent(c))
            if slot:
                v.night, v.doer, v.undo = slot.night, slot.doer or None, self.cover[c.system][slot.night]
                v.late = max(0, (self.day(slot.night) - c.due).days) if c.due else 0
                v.broken = nights[slot.night].against if c.pin is not None else []
            elif c.pin == -1:
                v.short = "You took it out of this week."
            else:
                v.short = self.short(c, nights)
            out[c.id] = v
        return Plan(
            changes=out, cover=self.cover, complete=complete, drills=self.drills,
            people=[PersonView(id=p.id, used=p.hours - st.left[p.id], hours=p.hours, works=sorted(set(st.works[p.id])),
                               on_call=[n for n in range(7) if p.id in self.on_call(n)]) for p in self.w.people],
            alone=self.alone(),
            away=[[n, p] for n in range(7) for p in dict.fromkeys((self.w.oncall[n].first, self.w.oncall[n].second))
                  if n in self.people[p].off],
            missed=[i for i, v in out.items() if v.due_this_week and (v.night is None or v.late)],
            uncovered=[i for i, v in out.items() if v.night is not None and not v.undo],
            points=round(sum(s.points for s in st.placed.values()), 2))

    def short(self, c: Change, nights: list[NightView]) -> str:
        """The reason that stands in the way most, on the nights of the window that are closest to possible."""
        nights = [n for n in nights if n.night in self.systems[c.system].nights and n.night not in self.w.frozen] or nights
        fewest = min(len(n.against) for n in nights)
        if not fewest:
            return "Other changes use the nights and hours it needs."
        near = [w for n in nights if len(n.against) == fewest for w in n.against]
        why = Counter(near).most_common(1)[0][0]
        if all(why in n.against for n in nights) and "that night" not in why:
            return why
        return f"{next(DAYS[n.night] for n in nights if len(n.against) == fewest and why in n.against)} was closest: {why}"

    def alone(self) -> list[Alone]:
        out = []
        for s in self.w.systems:
            able = [p for p in self.people if not self.cannot(s, p, 6)]
            if len(able) < 2:
                out.append(Alone(system=s.id, person=able[0] if able else ""))
        return out


def make_plan(w: Week, effort: int = SEARCH) -> Plan:
    return Planner(w, effort).view()


def in_time(p: Plan) -> set[str]:
    return {i for i, v in p.changes.items() if v.night is not None and not v.late}


def suggest(w: Week) -> list[Move]:
    """Tries each drill and each swap of the first on call, and keeps what helps most."""
    base = make_plan(w, QUICK_SEARCH)
    left = {p.id: p.hours - p.used for p in base.people}
    people = {p.id: p for p in w.people}
    moves = []

    def try_it(changed: Week, move: Move):
        p = make_plan(changed, QUICK_SEARCH)
        move.points = round(p.points - base.points, 2)
        was, now = in_time(base), in_time(p)
        move.gains, move.loses = sorted(now - was), sorted(was - now)
        move.misses = [i for i in move.loses if i in p.missed]
        if move.points > 1 or move.kind == "drill" and any(a.system == move.system for a in base.alone) and move.points > -1:
            moves.append(move)

    for s in w.systems:
        if len(w.drills) >= 6 or any(d.system == s.id for d in w.drills):
            continue
        teachers = sorted((p for p, level in s.skills.items() if level == 2 and p in people), key=lambda p: -left[p])
        for learner in people:
            if s.skills.get(learner, 0) == 2:
                continue
            # The teacher with most hours left who can be there
            for teacher in teachers:
                d = Drill(system=s.id, learner=learner, teacher=teacher)
                tried = w.model_copy(update={"drills": [*w.drills, d]})
                if not Planner(tried).drills[-1].problem:
                    try_it(tried, Move(kind="drill", **d.model_dump()))
                    break
    for a in range(7):
        for b in range(a + 1, 7):
            x, y = w.oncall[a], w.oncall[b]
            if x.first == y.first or b in people[x.first].off or a in people[y.first].off:
                continue
            calls = list(w.oncall)
            calls[a], calls[b] = OnCall(first=y.first, second=x.second), OnCall(first=x.first, second=y.second)
            if calls[a].first != calls[a].second and calls[b].first != calls[b].second:
                try_it(w.model_copy(update={"oncall": calls}), Move(kind="swap", nights=[a, b]))

    risky = {a.system for a in base.alone}
    facing = {s.id for s in w.systems if s.customers}
    moves.sort(key=lambda m: (-round(m.points), m.system not in risky, m.system not in facing, m.kind == "swap",
                              -left.get(m.learner, 0)))
    out, seen = [], set()
    for m in moves:
        key = m.system or "swap"
        if key not in seen:
            seen.add(key)
            out.append(m)
    return [explain(w, m) for m in out[:3]]


def message(w: Week, p: Plan) -> str:
    """The week in words, for the team and for the people above."""
    who, system = {x.id: x.name for x in w.people}, {s.id: s.name for s in w.systems}
    go = sorted((c for c in w.changes if p.changes[c.id].night is not None), key=lambda c: p.changes[c.id].night)
    lines = [f"Changes for the week of {w.monday.day} {w.monday:%B %Y}", ""]
    for c in go:
        v = p.changes[c.id]
        line = f"{DAYS[v.night]}: {c.title}. Does it: {who.get(v.doer, 'nobody yet')}. Can undo it: {names([who[x] for x in v.undo])}."
        line += f" Against the rules: {' '.join(v.broken)}" if v.broken else ""
        lines.append(line + (f" {v.late} {'day' if v.late == 1 else 'days'} after its deadline." if v.late else ""))
    waits = [c for c in w.changes if p.changes[c.id].night is None]
    if waits:
        lines += ["", "Does not go this week:"]
        lines += [f"- {c.title}" + (f", due {c.due.day} {c.due:%B}" if c.due else "") + f". {p.changes[c.id].short}" for c in waits]
    drills = [d for d, v in zip(w.drills, p.drills, strict=True) if not v.problem]
    if drills:
        lines += ["", "Recovery drills, Monday or Tuesday:"]
        lines += [f"- {system[d.system]}: {who[d.learner]} with the runbook, {who[d.teacher]} watches." for d in drills]
    if p.alone:
        lines += ["", "Depends on one person:"]
        lines += [f"- {system[a.system]}: {who.get(a.person, 'nobody can bring it back')}." for a in p.alone]
    return "\n".join(lines)


def explain(w: Week, m: Move) -> Move:
    title = {c.id: c.title for c in w.changes}
    who = {p.id: p.name for p in w.people}
    gain = f"{names([title[i] for i in m.gains])} can then go in time." if m.gains else ""
    if m.misses:
        gain += f" {names([title[i] for i in m.misses])} would miss {'its' if len(m.misses) == 1 else 'their'} deadline."
    if waits := [title[i] for i in m.loses if i not in m.misses]:
        gain += f" {names(waits)} would wait for a later week; the deadline allows it."
    if m.kind == "drill":
        s = next(s for s in w.systems if s.id == m.system)
        m.why = (f"{who[m.learner]} restores a test copy of {s.name} with the runbook on Monday or Tuesday, "
                 f"and {who[m.teacher]} watches. {DRILL_HOURS} hours each. " + (gain or "No change goes earlier this week, but the "
                 "system no longer depends on one person."))
    else:
        a, b = m.nights
        m.why = (f"{who[w.oncall[a].first]} takes {DAYS[b]} and {who[w.oncall[b].first]} takes {DAYS[a]}. "
                 f"No hours needed. {gain}")
    return m
