"""Answers an ask: who could do it, what would have to move, and whose date that would break."""
import itertools
import time
from collections.abc import Iterable
from typing import NamedTuple

from benchdesk.models import Engagement, Engineer, Plan
from benchdesk.schedule import NEVER, Bench, describe, num, say

MAX_TRIED = 9000  # keeps one answer to a few seconds on a small machine, whatever plan is loaded
MAX_WORK = 12  # seconds of processor time for the two questions that need many searches
MAX_WAIT = 45  # and of the reader's time; the answer says when either stopped it early
PLACES = ("date", "front", "paused")


class Limit:
    """Counts this thread's own processor time, so that a busy machine does not turn into a worse answer."""

    def __init__(self):
        self.work, self.wait = time.thread_time() + MAX_WORK, time.monotonic() + MAX_WAIT

    def over(self) -> bool:
        return time.thread_time() > self.work or time.monotonic() > self.wait


class NeedsAgreement(Exception):
    def __init__(self, customers: list[str]):
        super().__init__(", ".join(customers))
        self.customers = customers


class CannotCommit(Exception):
    pass


class Move(NamedTuple):
    kind: str  # reassign, pause or first
    at: int  # package index for reassign, engagement index otherwise
    to: int = -1


class Variant(NamedTuple):
    key: tuple
    owners: tuple[int, ...]
    places: tuple[str, ...]
    moves: tuple[Move, ...]


class Search:
    """Schedules variants of one plan, keeps the best and counts what was tried."""

    def __init__(self, bench: Bench, base: Bench, ask: int | None):
        self.b, self.ask, self.tried = bench, ask, 0
        self.base = [base.late(g, w) for g, w in enumerate(base.group_finish(base.simulate(base.owners, base.places)))]
        self.base_cost = sum(base.cost(g, n) for g, n in enumerate(self.base))
        self.seen: dict[tuple, Variant] = {}

    def score(self, owners: tuple[int, ...], places: tuple[str, ...], moves: tuple[Move, ...] = ()) -> Variant:
        if (owners, places) in self.seen:
            return self.seen[owners, places]
        self.tried += 1
        b, ask = self.b, self.ask
        done = b.group_finish(b.simulate(owners, places))
        late = [b.late(g, w) for g, w in enumerate(done)]
        if ask is None:
            broken = sum(n for g, n in enumerate(late) if b.groups[g].promised)
            asked = finish = 0
        else:
            broken = sum(max(0, n - self.base[g]) for g, n in enumerate(late) if g != ask and b.groups[g].promised)
            asked, finish = late[ask], NEVER if done[ask] is None else done[ask]
        cost = sum(b.cost(g, n) for g, n in enumerate(late) if g != ask)
        v = Variant((broken, asked, cost, len(moves), finish, PLACES.index(places[ask]) if ask is not None else 0),
                    owners, places, moves)
        self.seen[owners, places] = v
        return v

    def moves(self) -> list[Move]:
        b, out = self.b, []
        for g, group in enumerate(b.groups):
            if g == self.ask:
                continue
            if not group.promised and b.places[g] != "paused":
                out.append(Move("pause", g))
            if self.ask is None and group.promised and b.places[g] != "front":
                out.append(Move("first", g))
            for p in b.members[g]:
                out += [Move("reassign", p, e) for e, n in enumerate(b.need[p]) if n is not None and e != b.owners[p]]
        return out

    def _near(self, v: Variant) -> set[int] | None:
        """Engagements that share a person with the ask or with work already moved. Moving others cannot help it."""
        if self.ask is None:
            return None
        hot = {v.owners[p] for p in self.b.members[self.ask]} | {m.to for m in v.moves if m.kind == "reassign"}
        return {self.b.group_of[p] for p, e in enumerate(v.owners) if e in hot}

    def widen(self, seeds: Iterable[Variant], moves: list[Move]) -> list[Variant]:
        out = []
        for s in seeds:
            near = self._near(s)
            for m in moves:
                if near is not None and (self.b.group_of[m.at] if m.kind == "reassign" else m.at) not in near:
                    continue
                if self.tried >= MAX_TRIED:
                    return out
                if any(m.kind == x.kind and m.at == x.at for x in s.moves):
                    continue
                owners, places = list(s.owners), list(s.places)
                if m.kind == "reassign":
                    owners[m.at] = m.to
                else:
                    places[m.at] = "paused" if m.kind == "pause" else "front"
                out.append(self.score(tuple(owners), tuple(places), (*s.moves, m)))
        return out


def _find(plan: Plan, ask_id: str) -> Engagement:
    for g in plan.asks:
        if g.id == ask_id:
            return g
    raise KeyError(ask_id)


def _staffings(b: Bench, ask: int, wanted: int | None) -> list[tuple[int, ...]]:
    """Every way to staff the ask. A named engineer takes each package they are able to take."""
    fit = []
    for p in b.members[ask]:
        can = [e for e, n in enumerate(b.need[p]) if n is not None]
        fit.append([wanted] if wanted in can else can)
    return list(itertools.islice(itertools.product(*fit), MAX_TRIED // 9))


def _solve(plan: Plan, ask_id: str) -> tuple[Search, dict[str, Variant]] | str:
    """The three ways to take the ask, or the reason nobody can."""
    ask = _find(plan, ask_id)
    b = Bench(plan, [*plan.committed, ask])
    a = len(plan.committed)
    for p in b.members[a]:
        if all(n is None for n in b.need[p]):
            pk = b.packages[p]
            has = [i for i, e in enumerate(plan.engineers) if pk.skill in e.lead + e.learning]
            if not has:
                return f"nobody on the bench does {pk.skill}, which '{pk.name}' needs"
            return f"nobody who does {pk.skill} can take '{pk.name}': " + "; ".join(b.refusal[p][i] for i in has)
    s = Search(b, Bench(plan), a)
    kept, before = tuple(b.owners[:-len(b.members[a])]), tuple(b.places[:-1])
    wanted = next((i for i, e in enumerate(plan.engineers) if e.name == ask.requested_owner), None)
    # As asked: the named engineer, before everything else. Whoever fills the rest is chosen for the earliest finish.
    asked = min((s.score(kept + w, (*before, "front")) for w in _staffings(b, a, wanted)),
                key=lambda v: (v.key[4], v.key[0], v.key[2]))
    still = [s.score(kept + w, (*before, pl)) for pl in PLACES for w in _staffings(b, a, None)]
    behind = min((v for v in still if v.places[-1] == "paused"), key=lambda v: (v.key[4], v.key))
    pool = [*still, asked]
    if min(pool).key[:3] != (0, 0, s.base_cost):
        moves = s.moves()
        one = s.widen(sorted(still)[:300], moves)
        pool += one
        if min(pool).key[:2] != (0, 0):
            pool += s.widen(sorted([*still, *one])[:12], moves)
    return s, {"asked": asked, "best": min(pool), "behind": behind}


def answer(plan: Plan, ask_id: str) -> dict:
    ask = _find(plan, ask_id)
    solved = _solve(plan, ask_id)
    if isinstance(solved, str):
        why = f"{solved[0].upper()}{solved[1:]}."
        return {"id": ask_id, "verdict": "no", "headline": why, "options": [], "tried": 0,
                "reply": f"{ask.customer}, {ask.title}:\nMy answer is no for {say(ask.due)}. {why}"}
    s, found = solved
    options = [_option(s, k, v) for k, v in found.items()]
    best = options[1]
    verdict = _verdict(ask, found["best"], s)
    return {"id": ask_id, "verdict": verdict, "headline": _headline(ask, verdict, best, any(o["ask"]["finish"] for o in options)), "options": options,
            "tried": s.tried, "reply": _reply(plan, ask, verdict, options)}


def _verdict(ask: Engagement, best: Variant, s: Search) -> str:
    broken, late, cost, moves, finish, _ = best.key
    if finish == NEVER or broken:
        return "no"
    if late:
        return "later"
    added = cost - s.base_cost
    if added > 0 and ask.value and added >= ask.value:
        return "not_worth"
    return "yes_if" if moves or added > 0 else "yes"


def _option(s: Search, key: str, v: Variant) -> dict:
    b, a = s.b, s.ask
    sched = describe(b, list(v.owners), list(v.places), a)
    base = describe(b_base := Bench(b.plan), b_base.owners, b_base.places)
    was = {g["id"]: g for g in base["engagements"]}
    rows = sched["engagements"]
    broken, slipped, thin = [], [], []
    for g in rows[:a]:
        if g["windows_late"] > was[g["id"]]["windows_late"]:
            line = {k: g[k] for k in ("id", "label", "date_type", "due", "ready_by", "finish", "lands_on", "why",
                                      "cost")}
            line["added"] = g["cost"] - was[g["id"]]["cost"]
            (broken if g["promised"] else slipped).append(line)
        elif g["promised"] and g["slack_weeks"] == 0 and (was[g["id"]]["slack_weeks"] or 0) > 0:
            thin.append(g["label"])
    return {"key": key, "on_time": rows[a]["windows_late"] == 0, "ask": rows[a], "broken": broken, "slipped": slipped,
            "thin": thin, "changes": _changes(b, v.moves), "added_cost": v.key[2] - s.base_cost, "schedule": sched}


def _changes(b: Bench, moves: Iterable[Move]) -> list[dict]:
    out = []
    for m in moves:
        if m.kind == "reassign":
            g, p = b.groups[b.group_of[m.at]], b.packages[m.at]
            label = b.label(b.group_of[m.at])
            extra = f" (+{num(b.plan.rules.handover_hours)} h handover)" if p.started else ""
            text = f"{label}: {p.name} moves from {b.names[b.owners[m.at]]} to {b.names[m.to]}{extra}"
        else:
            g = b.groups[m.at]
            text = f"{b.label(m.at)}: goes " + ("behind all other work" if m.kind == "pause" else "first")
        out.append({"kind": m.kind, "id": g.id, "text": text})
    return out


def _headline(ask: Engagement, verdict: str, best: dict, can_finish: bool) -> str:
    row = best["ask"]
    if verdict == "yes":
        return f"{say(ask.due)} fits. Nobody has to move."
    if verdict == "yes_if":
        n = len(best["changes"])
        what = [f"{n} package{'s' * (n > 1)} of other work can move"] if n else []
        what += ["internal work may slip"] if best["added_cost"] > 0 else []
        return f"{say(ask.due)} fits, if {' and '.join(what)}."
    if verdict == "not_worth":
        return f"It fits, but the internal delay costs ${best['added_cost']:,.0f} and the ask is worth ${ask.value:,.0f}."
    if verdict == "later":
        if ask.date_type == "renewal":
            return f"Not for {say(ask.due)}. You can promise {say(row['lands_on'])} without breaking another promise."
        return f"Not by {say(ask.due)}. It can be ready on {say(row['finish'])} without breaking a promise."
    if not can_finish:
        return "Nobody on the bench can finish this within a year."
    return "It cannot be finished without breaking a date already promised."


def _reply(plan: Plan, ask: Engagement, verdict: str, options: list[dict]) -> str:
    """A note the leader can send to whoever asked. Every figure comes from the schedule."""
    asked, best = options[0], options[1]
    lines = [f"{ask.customer}, {ask.title}:"]
    row = best["ask"]
    *others, last = dict.fromkeys(p["owner"] for p in row["packages"])
    who = f"{', '.join(others)} and {last}" if others else last
    if verdict in ("yes", "yes_if"):
        lines.append(f"We can do this for {say(ask.due)}. {who} will do the work, ready {say(row['finish'])}.")
    elif verdict == "later":
        new = row["lands_on"] if ask.date_type == "renewal" else row["finish"]
        lines.append(f"We cannot do {say(ask.due)}. The date I can stand behind is {say(new)}.")
    else:
        lines.append(f"My answer is no for {say(ask.due)}.")
    if verdict in ("yes", "yes_if", "later"):
        if best["changes"]:
            lines.append(f"Other work has to move for this. {'. '.join(c['text'] for c in best['changes'])}.")
        lines += [f"{x['label']} slips from {say(x['due'])} to {say(x['finish'])}." for x in best["slipped"] if x["finish"]]
    for x in asked["broken"]:
        name = f" with {ask.requested_owner} on it" if ask.requested_owner else ""
        effect = f"move {x['label']} from {say(x['due'])} to {say(x['lands_on'])}" if x["lands_on"] else \
            f"leave {x['label']} without a date"
        lines.append(f"Doing it first{name} would {effect}.")
    return "\n".join(lines)


def _apply(b: Bench, v: Variant) -> list[Engagement]:
    out = []
    for g, group in enumerate(b.groups):
        new = group.model_copy(deep=True, update={"place": v.places[g]})
        for p, i in zip(new.packages, b.members[g], strict=True):
            if v.owners[i] != b.owners[i]:
                p.owner = b.names[v.owners[i]]
                # The handover is real work from now on, and the new owner has not started.
                if p.started and b.owners[i] >= 0:
                    p.hours, p.started = p.hours + b.plan.rules.handover_hours, False
        out.append(new)
    return out


def commit(plan: Plan, ask_id: str, option: str, agreed: list[str]) -> Plan:
    solved = _solve(plan, ask_id)
    if isinstance(solved, str):
        raise CannotCommit(f"No plan to commit: {solved}")
    s, found = solved
    o = _option(s, option, found[option])
    if o["ask"]["finish_week"] is None or any(x["lands_on"] is None for x in o["broken"]):
        raise CannotCommit("This plan leaves work that never finishes, so it cannot be committed")
    missing = [x["label"] for x in o["broken"] if x["id"] not in agreed]
    if missing:
        raise NeedsAgreement(missing)
    return _place(plan, ask_id, s, found[option], o)


def _place(plan: Plan, ask_id: str, s: Search, v: Variant, o: dict) -> Plan:
    groups = _apply(s.b, v)
    moved = {x["id"]: x["lands_on"] for x in o["broken"]}
    if not o["on_time"]:
        moved[ask_id] = o["ask"]["lands_on"]
    for i, g in enumerate(groups):
        if g.id in moved:
            g.due, g.queue_date = moved[g.id], s.b.queue[i]
    return Plan.model_validate(plan.model_copy(update={
        "committed": groups, "asks": [x for x in plan.asks if x.id != ask_id]}).model_dump())


def repair(plan: Plan) -> dict:
    """Fewest changes that put every promised date back, or the least bad plan and what is still broken."""
    b = Bench(plan)
    s = Search(b, b, None)
    start = s.score(tuple(b.owners), tuple(b.places))
    best, layer = start, [start]
    for _ in range(3):
        if best.key[0] == 0:
            break
        layer = sorted(s.widen(layer[:40], s.moves()))
        best = min([best, *layer])
    after = plan.model_copy(update={"committed": _apply(b, best)})
    sched = describe(b, list(best.owners), list(best.places))
    still = [{k: g[k] for k in ("id", "label", "due", "lands_on", "why", "blocked")}
             for g in sched["engagements"] if g["promised"] and g["windows_late"]]
    return {"needed": start.key[0] > 0, "fixed": best.key[0] == 0, "changes": _changes(b, best.moves),
            "still_broken": still, "added_cost": best.key[2] - start.key[2], "tried": s.tried, "schedule": sched,
            "plan": after.model_dump(mode="json")}


def _is_yes(plan: Plan, ask_id: str) -> tuple[Search, Variant] | None:
    solved = _solve(plan, ask_id)
    if isinstance(solved, str):
        return None
    s, found = solved
    return (s, found["best"]) if _verdict(_find(plan, ask_id), found["best"], s) in ("yes", "yes_if") else None


def unlock(plan: Plan, ask_id: str) -> dict:
    """The smallest single thing that would turn the answer into a yes: a hire, some training, or less scope."""
    ask = _find(plan, ask_id)
    if _is_yes(plan, ask_id):
        return {"already": True, "levers": [], "complete": True}
    levers, stop = [], Limit()
    names = {e.name for e in plan.engineers}
    for skill in dict.fromkeys(p.skill for p in ask.packages):
        if stop.over():
            break
        extra = Engineer(name=next(n for n in ("Contractor", "Contractor 2", "New contractor") if n not in names),
                         utc_offset=ask.utc_offset, hours=30, out_weeks=[1, 2], lead=[skill])
        # model_copy skips the 25-person limit on purpose: a full bench may still ask about one more.
        if _is_yes(plan.model_copy(update={"engineers": [*plan.engineers, extra]}), ask_id):
            levers.append({"kind": "contractor", "text": f"A {skill} contractor from week 3, 30 h a week"})
        for i, e in enumerate(plan.engineers):
            if skill in e.learning and not stop.over():
                up = e.model_copy(update={"lead": [*e.lead, skill]})
                people = [*plan.engineers[:i], up, *plan.engineers[i + 1:]]
                if _is_yes(plan.model_copy(update={"engineers": people}), ask_id):
                    levers.append({"kind": "train", "text": f"{e.name} able to lead {skill} instead of learning it"})
    for i, p in enumerate(ask.packages):
        for cut in (10, 20, 30, 40, 50):
            if stop.over():
                break
            less = p.model_copy(update={"hours": p.hours * (100 - cut) / 100})
            small = ask.model_copy(update={"packages": [*ask.packages[:i], less, *ask.packages[i + 1:]]})
            asks = [small if x.id == ask_id else x for x in plan.asks]
            if _is_yes(plan.model_copy(update={"asks": asks}), ask_id):
                levers.append({"kind": "scope", "text": f"{num(p.hours * cut / 100)} h less in '{p.name}' "
                                                        f"({num(p.hours)} h down to {num(less.hours)} h)"})
                break
    return {"already": False, "levers": levers, "complete": not stop.over()}


def best_set(plan: Plan) -> dict:
    """Which asks to take together. Tries them in every order, because taking one changes the answer to the next."""
    states = {frozenset(): (0.0, plan, [])}
    layer, stop = [frozenset()], Limit()
    for _ in plan.asks:
        found: dict[frozenset, tuple] = {}
        for taken in layer:
            net, at, order = states[taken]
            for ask in at.asks:
                if stop.over():
                    break
                yes = _is_yes(at, ask.id)
                if yes is None:
                    continue
                s, v = yes
                total = net + ask.value - (v.key[2] - s.base_cost)
                key = taken | {ask.id}
                if key not in found or total > found[key][0]:
                    found[key] = (total, _place(at, ask.id, s, v, _option(s, "best", v)), [*order, ask.id])
        states |= found
        layer = list(found)
    net, after, order = max(states.values(), key=lambda s: (s[0], -len(s[2])))
    value = sum(g.value for g in plan.asks if g.id in order)
    complete = not stop.over()
    left = [{"id": g.id, "label": f"{g.customer}: {g.title}",
             "headline": answer(after, g.id)["headline"] if complete else "Not reached in the time allowed."}
            for g in after.asks]
    return {"take": order, "value": value, "internal_cost": round(value - net, 2), "left": left,
            "combinations": len(states) - 1, "complete": complete, "plan": after.model_dump(mode="json")}
