"""Exhaustive search over change plans.

Every limit in the brief is either fixed on the clock or gets easier when other work ends sooner. So if any plan
works, one works in which each change, taken in order, starts at the earliest moment the rules allow. Trying all
orders and owners that way is a proof, not a guess, and the start times never need a grid.
"""
import itertools
import time
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass, field

from .model import Change, Scenario, fmt
from .rules import RULES, Plan, Slot, check, shared

STEP = 15
NODES = 30_000
TIES = 200
# Set per request, so a hostile brief cannot hold a shared machine. A search cut short is never called a proof.
stop_at: ContextVar[float] = ContextVar("stop_at", default=float("inf"))


@dataclass
class Search:
    plans: list[Plan] = field(default_factory=list)
    proven: bool = True


@dataclass
class Best(Search):
    deferred: list[tuple[str, ...]] = field(default_factory=list)


@dataclass
class Correction:
    plan: Plan | None
    edited: list[str]
    proven: bool


class Solver:
    def __init__(self, sc: Scenario, forget: frozenset[str] = frozenset()):
        self.sc, self.forget = sc, forget
        t = sc.t
        self.windows = [(t(w.opens), t(w.closes)) for w in sc.windows]
        self.shift = {p.name: (t(p.on), t(p.off)) for p in sc.people}
        self.owners = {c.id: self._owners(c) for c in sc.changes}
        self.frozen = {c.id: [] if "freeze" in forget else
                       [(t(f.starts), t(f.ends)) for f in sc.freezes if f.system in c.takes_down] for c in sc.changes}
        self.backup = {c.id: t(c.backup_ready) if c.backup_ready and "backup" not in forget else 0 for c in sc.changes}
        self.due = {c.id: t(c.due) if c.due and "deadline" not in forget else None for c in sc.changes}
        self.after = {c.id: [] if "order" in forget else c.after for c in sc.changes}
        self.clash = {(a.id, b.id) for a in sc.changes for b in sc.changes
                      if a is not b and "shared_system" not in forget and shared(a, b)}

    def _owners(self, c: Change) -> list[str]:
        pool = [p.name for p in self.sc.people] if "qualified" in self.forget else c.can_do
        return [p for p in pool if "approver" in self.forget or p != c.approved_by]

    def _fits(self, c: Change, owner: str, start: int, placed: Plan) -> bool:
        end = start + c.minutes
        back = end + (0 if "backout" in self.forget else c.backout)
        if "window" not in self.forget and not any(o <= start and back <= x for o, x in self.windows):
            return False
        on, off = self.shift[owner]
        if "shift" not in self.forget and (start < on or back > off):
            return False
        if start < self.backup[c.id] or (self.due[c.id] is not None and end > self.due[c.id]):
            return False
        if any(start < b and back > a for a, b in self.frozen[c.id]):
            return False
        for other, s in placed.items():
            o_end = s.start + self.sc.by_id[other].minutes
            if other in self.after[c.id] and start < o_end:
                return False
            if c.id in self.after[other] and end > s.start:
                return False
            if start < o_end and s.start < end and (
                    (owner == s.owner and "one_job" not in self.forget) or (c.id, other) in self.clash):
                return False
        return True

    def _earliest(self, c: Change, owner: str, placed: Plan) -> int | None:
        moments = {o for o, _ in self.windows} | {self.shift[owner][0], self.backup[c.id]}
        moments |= {b for _, b in self.frozen[c.id]}
        moments |= {s.start + self.sc.by_id[i].minutes for i, s in placed.items()}
        return next((m for m in sorted(moments) if m >= self.windows[0][0] and self._fits(c, owner, m, placed)), None)

    def run(self, ids: list[str], pins: Plan | None = None, every: bool = False,
            prefer: Callable[[str, str], int] | None = None) -> Search:
        """Plans for exactly `ids`, everything as early as possible. `every` keeps all equally good ones."""
        pins = pins or {}
        out, best, seen, left = Search(), [None], set(), [NODES]
        todo = [self.sc.by_id[i] for i in ids if i not in pins]

        def cost(c: Change, owner: str, start: int) -> tuple[int, int]:
            return (prefer(c.id, owner) if prefer else 0, start + c.minutes)

        def go(placed: Plan, spent: tuple[int, int]) -> None:
            key = frozenset(placed.items())
            if key in seen or not out.proven:
                return
            seen.add(key)
            left[0] -= 1
            if left[0] < 0 or time.monotonic() > stop_at.get():
                out.proven = False
                return
            rest = [c for c in todo if c.id not in placed]
            if not rest:
                if best[0] is None or spent < best[0]:
                    best[0] = spent
                    out.plans.clear()
                if spent == best[0] and (every or not out.plans) and len(out.plans) < TIES:
                    out.plans.append(dict(placed))
                return
            options = []
            bound = spent
            for c in rest:
                here = [(cost(c, o, t), o, t) for o in self.owners[c.id]
                        if (t := self._earliest(c, o, placed)) is not None]
                if not here:
                    return
                bound = (bound[0] + min(h[0][0] for h in here), bound[1] + min(h[0][1] for h in here))
                if all(a in placed or a not in ids for a in self.after[c.id]):
                    options += [(h[0], c.id, h[1], h[2]) for h in here]
            if best[0] is not None and (bound > best[0] or (not every and bound == best[0])):
                return
            for (p, e), cid, owner, start in sorted(options):
                go({**placed, cid: Slot(start, owner)}, (spent[0] + p, spent[1] + e))

        go(dict(pins), (0, 0))
        return out

    def scopes(self):
        """Sets of changes to leave out, smallest first. Whatever depends on a deferred change goes with it."""
        optional = [c.id for c in self.sc.changes if not c.must]
        for k in range(len(optional) + 1):
            yield [out for out in itertools.combinations(optional, k)
                   if not any(set(self.after[c.id]) & set(out) and c.id not in out for c in self.sc.changes)]


def best_plans(sc: Scenario, forget: frozenset[str] = frozenset()) -> Best:
    """All plans that leave out as few changes as possible and finish each one as early as possible."""
    solver, best = Solver(sc, forget), Best()
    for group in solver.scopes():
        totals = []
        for out in group:
            found = solver.run([c.id for c in sc.changes if c.id not in out], every=True)
            best.proven &= found.proven
            if found.plans:
                totals.append((sum(s.start for s in found.plans[0].values()), out, found.plans))
        if totals:
            best.deferred = [out for _, out, _ in totals]
            low = min(t for t, _, _ in totals)
            best.plans = [p for t, _, plans in totals if t == low for p in plans]
            return best
    return best


def solvable(sc: Scenario, forget: frozenset[str] = frozenset(), ids: list[str] | None = None) -> bool:
    """Whether the changes that have to happen can all be done. A search cut short counts as solvable."""
    must = ids if ids is not None else closure(sc, {c.id for c in sc.changes if c.must})
    solver = Solver(sc, forget)
    found = solver.run(must)
    return bool(found.plans) or not found.proven


def closure(sc: Scenario, ids: set[str]) -> list[str]:
    grown = set(ids)
    while more := {a for i in grown for a in sc.by_id[i].after} - grown:
        grown |= more
    return [c.id for c in sc.changes if c.id in grown]


def edited(sc: Scenario, path: list, value) -> Scenario | None:
    raw = sc.model_dump()
    node = raw
    for p in path[:-1]:
        node = node[p]
    node[path[-1]] = value
    try:
        return Scenario.model_validate(raw)
    except ValueError:
        return None


def facts(sc: Scenario) -> list[dict]:
    """Every number in the brief that can be moved, with the direction that makes the scenario easier."""
    out = []

    def add(rule: str, label: str, path: list, easier: int, change: str | None = None) -> None:
        out.append({"rule": rule, "label": label, "path": path, "easier": easier, "change": change})

    for i, w in enumerate(sc.windows):
        name = "Window" if len(sc.windows) == 1 else f"Window {w.opens}"
        add("window", f"{name} closes", ["windows", i, "closes"], 1)
        add("window", f"{name} opens", ["windows", i, "opens"], -1)
    for i, c in enumerate(sc.changes):
        add("backout", f"{c.id} backout minutes", ["changes", i, "backout"], -1, c.id)
        if c.due:
            add("deadline", f"{c.id} due", ["changes", i, "due"], 1, c.id)
        if c.backup_ready:
            add("backup", f"{c.id} backup ready", ["changes", i, "backup_ready"], -1, c.id)
        add("minutes", f"{c.id} work minutes", ["changes", i, "minutes"], -1, c.id)
    for i, f in enumerate(sc.freezes):
        add("freeze", f"{f.system} freeze ends", ["freezes", i, "ends"], -1)
    for i, p in enumerate(sc.people):
        add("shift", f"{p.name} shift ends", ["people", i, "off"], 1)
        add("shift", f"{p.name} shift starts", ["people", i, "on"], -1)
    return out


def moved(sc: Scenario, fact: dict, by: int):
    """The fact moved by `by` minutes, or None where the calendar or common sense stops it."""
    node = sc.model_dump()
    for p in fact["path"]:
        node = node[p]
    if isinstance(node, int):
        value = node + by
        return value if value >= (0 if fact["rule"] == "backout" else STEP) else None
    t = sc.t(node) + by
    return fmt(sc, t) if 0 <= t < 7 * 1440 else None


def move(sc: Scenario, fact: dict, by: int) -> tuple[Scenario, dict] | None:
    value = moved(sc, fact, by)
    changed = edited(sc, fact["path"], value) if value is not None else None
    if changed is None:
        return None
    node = sc.model_dump()
    for p in fact["path"]:
        node = node[p]
    return changed, {"label": fact["label"], "path": fact["path"], "from": node, "to": value, "minutes": abs(by)}


def conflict(sc: Scenario) -> dict | None:
    """For a brief without an answer: the smallest set of rules and changes that cannot all hold, and ways out."""
    must = closure(sc, {c.id for c in sc.changes if c.must})
    if solvable(sc):
        return None
    ids = set(must)
    for i in must:
        fewer = ids - {i}
        if closure(sc, fewer) == [c.id for c in sc.changes if c.id in fewer] and not solvable(sc, ids=list(fewer)):
            ids = fewer
    ordered = [c for c in must if c in ids]
    forget: set[str] = set()
    for r in RULES:
        if not solvable(sc, frozenset(forget | {r}), ordered):
            forget.add(r)
    rules = [r for r in RULES if r not in forget]
    fixes = []
    for fact in facts(sc):
        if (fact["rule"] not in [*rules, "minutes"]) or (fact["change"] and fact["change"] not in ids):
            continue
        for k in range(1, 33):
            step = move(sc, fact, fact["easier"] * STEP * k)
            if step is None:
                break
            if best_plans(step[0]).plans:
                fixes.append(step[1])
                break
    fixes.sort(key=lambda f: f["minutes"])
    return {"rules": rules, "changes": ordered, "fixes": fixes}


def _forgetful(sc: Scenario, rule: str) -> tuple[int, int, Plan | None, bool]:
    best = best_plans(sc, frozenset({rule}))
    wrong = [p for p in best.plans if check(sc, p)]
    # Prefer a plan that breaks the forgotten rule itself over one that only breaks a rule next to it
    shown = next((p for p in wrong if any(b.rule == rule for b in check(sc, p))), wrong[0] if wrong else None)
    return len(wrong), len(best.plans), shown, best.proven and len(best.plans) < TIES


def applies(sc: Scenario, rule: str) -> bool:
    return {"freeze": bool(sc.freezes), "backup": any(c.backup_ready for c in sc.changes),
            "deadline": any(c.due for c in sc.changes), "order": any(c.after for c in sc.changes),
            "approver": any(c.approved_by in c.can_do for c in sc.changes)}.get(rule, True)


def analyse(sc: Scenario) -> dict:
    """Does each rule in the brief catch the planner who forgets it?

    The forgetful planner keeps every other rule, does as many changes as possible and starts each as early as
    possible. If its plan is still right, a grader learns nothing from this rule.
    """
    best = best_plans(sc)
    if not best.plans:
        return {"solvable": False, "proven": best.proven, "conflict": conflict(sc), "traps": [], "deferred": []}
    traps = []
    for rule, title in RULES.items():
        if not applies(sc, rule):
            traps.append({"rule": rule, "title": title, "status": "absent", "wrong": 0, "of": 0,
                          "text": "The brief gives no fact for this rule.", "fix": None})
            continue
        wrong, of, sample, proven = _forgetful(sc, rule)
        status = "unknown" if not proven else "catches" if of and wrong == of else "sometimes" if wrong else "never"
        if sample:
            broken = check(sc, sample)
            b = next((b for b in broken if b.rule == rule), broken[0])
            text = f"{b.change}: {b.text}"
        elif not proven:
            text = "The search ran out of time before it could tell."
        else:
            text = "A plan that ignores this rule still comes out right."
        traps.append({"rule": rule, "title": title, "status": status, "wrong": wrong, "of": of, "text": text,
                      "proven": proven, "fix": _tighten(sc, rule) if status == "never" else None})
    return {"solvable": True, "proven": best.proven, "conflict": None, "traps": traps,
            "deferred": [list(d) for d in best.deferred]}


def _tighten(sc: Scenario, rule: str) -> dict | None:
    found = []
    for fact in (f for f in facts(sc) if f["rule"] == rule):
        for k in range(1, 25):
            step = move(sc, fact, -fact["easier"] * STEP * k)
            if step is None or not solvable(step[0]):
                break
            wrong, of, _, proven = _forgetful(step[0], rule)
            if proven and of and wrong == of:
                found.append(step[1])
                break
    return min(found, key=lambda f: f["minutes"], default=None)


def correct(sc: Scenario, given: Plan) -> Correction:
    """The valid plan that keeps as many of the answer's own decisions as possible."""
    best = best_plans(sc)
    solver = Solver(sc)
    options = []
    for out in best.deferred:
        keep = [c.id for c in sc.changes if c.id not in out]
        forced = {i for i in keep if i not in given or given[i].owner is None}
        dropped = [i for i in out if i in given]
        options.append((out, keep, forced, dropped))
    proven = best.proven
    for size in range(len(sc.changes) + 1):
        found = []
        for _, keep, forced, dropped in options:
            extra = size - len(dropped) - len(forced)
            free = [i for i in keep if i not in forced]
            if extra < 0 or extra > len(free):
                continue
            for more in itertools.combinations(free, extra):
                moving = forced | set(more)
                pins = {i: given[i] for i in keep if i not in moving}
                if any(b.change in pins and b.rule not in ("required", "order")
                       or b.rule == "order" and all(a in pins for a in sc.by_id[b.change].after)
                       for b in check(sc, pins)):
                    continue
                run = solver.run(keep, pins,
                                 prefer=lambda c, o: int(c in given and given[c].owner not in (None, o)))
                proven &= run.proven
                for p in run.plans:
                    changed = [i for i in keep if given.get(i) != p[i]]
                    owners = sum(i in given and given[i].owner != p[i].owner for i in changed)
                    found.append((owners, sum(s.start for s in p.values()), sorted([*changed, *dropped]), p))
        if found:
            owners, _, changed, plan = min(found, key=lambda f: f[:3])
            return Correction({c.id: plan[c.id] for c in sc.changes if c.id in plan}, changed, proven)
    return Correction(None, [], proven)
