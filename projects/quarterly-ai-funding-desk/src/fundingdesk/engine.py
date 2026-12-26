"""Which asks to fund, given what each claim is really worth and what the shared teams can carry.

Asks are not independent: two tools on one process share its hours, one contract can only be ended once,
and some work is worth nothing except that other work needs it. So sets are scored, not asks, and every
set is tried (16 asks at most).
"""
from datetime import date

import numpy as np

from .model import RESOURCES, Agenda, Ask, Inputs

LABEL = {"security": "Security review", "data": "Data engineering", "ai": "AI engineering",
         "legal": "Legal and privacy", "funds": "Funding"}
STEP = {"idea": "start the pilot", "pilot": "go to production", "live": "roll out further"}
GRACE_DAYS = 60
IMPOSSIBLE = np.iinfo(np.int64).min


def usd(x: float) -> str:
    return f"-${-x:,.0f}" if round(x) < 0 else f"${x:,.0f}"


def amount(resource: str, n: float) -> str:
    return usd(n) if resource == "funds" else f"{n:,.0f} day{'' if n == 1 else 's'}"


def names(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


class Desk:
    def __init__(self, agenda: Agenda, today: date):
        self.g, self.today, self.asks = agenda, today, agenda.asks
        self.n = len(self.asks)
        self.index = {a.id: i for i, a in enumerate(self.asks)}
        self.process = {p.name: p for p in agenda.processes}
        sets = np.arange(1 << self.n, dtype=np.int32)
        self.has = [(sets >> i & 1).astype(bool) for i in range(self.n)]
        self.loads = {r: self._sum([getattr(a, "cost" if r == "funds" else r) for a in self.asks]) for r in RESOURCES}
        self.days = sum(self.loads[r] for r in RESOURCES[:4])
        self.whole = np.ones(1 << self.n, dtype=bool)
        for i, a in enumerate(self.asks):
            for d in self._waits_for(a):
                self.whole &= ~self.has[i] | self.has[d]
        self.value = self.score(agenda.policy.estimate)
        self.blockers = [self._blockers(a) for a in self.asks]
        self.dead = [self._dead(a) for a in self.asks]
        self.required = self._closure([i for i, a in enumerate(self.asks) if a.must_do or a.id in agenda.force])
        self.required_base = self._closure([i for i, a in enumerate(self.asks) if a.must_do])
        self.rules = self._rules(self.required, [self.index[i] for i in agenda.out])

    def _sum(self, per_ask):
        total = np.zeros(1 << self.n)
        for i, x in enumerate(per_ask):
            total += self.has[i] * float(x)
        return total

    def _waits_for(self, a: Ask) -> list[int]:
        return [self.index[d] for d in a.needs if self.asks[self.index[d]].stage != "live"]

    def _closure(self, start: list[int]) -> list[int]:
        seen, todo = set(), list(start)
        while todo:
            i = todo.pop()
            if i not in seen:
                seen.add(i)
                todo += self._waits_for(self.asks[i])
        return sorted(seen)

    # ---- what a claim is worth

    def _weight(self, a: Ask, estimate: float) -> float:
        return {"measured": 100, "no_baseline": self.g.policy.no_baseline, "estimate": estimate}[a.evidence] / 100

    def _counted(self, a: Ask) -> float:
        return a.cash_pct / 100 + (1 - a.cash_pct / 100) * self.g.policy.freed_time / 100

    def _share(self, a: Ask) -> float:
        return a.saving_pct / 100 * a.adoption_pct / 100

    def _process_order(self, estimate: float) -> dict[str, list[int]]:
        """Best proven first, then the larger saving: the later one only gets the hours that are left."""
        out: dict[str, list[int]] = {}
        for i in sorted(range(self.n), key=lambda i: (-self._weight(self.asks[i], estimate),
                                                      -self._share(self.asks[i]), i)):
            if self.asks[i].process:
                out.setdefault(self.asks[i].process, []).append(i)
        return out

    def _contract_order(self, estimate: float) -> dict[str, list[int]]:
        out: dict[str, list[int]] = {}
        for i in sorted(range(self.n),
                        key=lambda i: (-self.asks[i].other_cash * self._weight(self.asks[i], estimate), i)):
            if self.asks[i].cash_source:
                out.setdefault(self.asks[i].cash_source.lower(), []).append(i)
        return out

    def _run_and_cost(self, a: Ask, estimate: float) -> tuple[float, float]:
        """A pilot that fails never runs, so an idea carries its running cost as often as its benefit."""
        return a.run_cost * (self._weight(a, estimate) if a.stage == "idea" else 1), a.cost

    def score(self, estimate: float) -> np.ndarray:
        """First-year net of every set, in cents so that equal is equal."""
        total = np.zeros(1 << self.n)
        for i, a in enumerate(self.asks):
            own = 0 if a.cash_source else a.other_cash * self._weight(a, estimate)
            total += self.has[i] * (own - sum(self._run_and_cost(a, estimate)))
        for name, order in self._process_order(estimate).items():
            p = self.process[name]
            left = np.ones(1 << self.n)
            taken: dict[str, np.ndarray] = {}
            for i in order:
                a = self.asks[i]
                acts = self.has[i]
                if a.capability:
                    before = taken.get(a.capability.lower(), np.zeros(1 << self.n, dtype=bool))
                    taken[a.capability.lower()] = before | acts
                    acts = acts & ~before
                freed = left * acts * self._share(a)
                total += freed * p.hours * p.rate * self._counted(a) * self._weight(a, estimate)
                left -= freed
        for order in self._contract_order(estimate).values():
            ended = np.zeros(1 << self.n, dtype=bool)
            for i in order:
                a = self.asks[i]
                total += (self.has[i] & ~ended) * (a.other_cash * self._weight(a, estimate))
                ended |= self.has[i]
        return np.rint(total * 100).astype(np.int64)

    def explain(self, members: list[int]) -> dict[int, dict]:
        """The same money as score(), ask by ask, with the reason for every dollar that does not count."""
        est = self.g.policy.estimate
        hours, twins = dict.fromkeys(members, 0.0), {}
        for order in self._process_order(est).values():
            left, taken = 1.0, {}
            for i in order:
                if i not in members:
                    continue
                a = self.asks[i]
                cap = a.capability.lower()
                if cap and cap in taken:
                    twins[i] = taken[cap]
                    continue
                if cap:
                    taken[cap] = i
                hours[i] = left * self._share(a) * self.process[a.process].hours
                left -= left * self._share(a)
        first = {}
        for order in self._contract_order(est).values():
            present = [i for i in order if i in members]
            first |= {i: present[0] for i in present}
        out = {}
        for i in members:
            a, w = self.asks[i], self._weight(self.asks[i], est)
            p = self.process.get(a.process)
            alone_hours = self._share(a) * p.hours if p else 0.0
            worth = alone_hours * (p.rate if p else 0)
            cash = worth * self._counted(a) + a.other_cash
            real = hours[i] * (p.rate if p else 0) * self._counted(a)
            real += a.other_cash if first.get(i, i) == i else 0
            run, cost = self._run_and_cost(a, est)
            out[i] = {"claimed": a.claimed, "not_in_hours": a.claimed - worth - a.other_cash, "hours": alone_hours,
                      "worth": worth + a.other_cash, "no_lever": worth - worth * self._counted(a),
                      "unproven": cash * (1 - w), "alone": cash * w, "twice": (cash - real) * w,
                      "stands": real * w, "run": run, "cost": cost, "net": real * w - run - cost}
        return out

    # ---- what may be funded

    def _blockers(self, a: Ask) -> list[str]:
        out = []
        if not a.owner:
            out.append("it has no business owner, so nobody answers for the benefit")
        if a.stage != "idea" and a.evidence == "estimate" and a.claimed + a.other_cash > 0:
            late = (self.today - a.exit_date).days if a.exit_date else 0
            passed = f", and its exit date passed {late} days ago" if late > 0 else ""
            out.append(f"it is running but nobody has measured the result{passed}")
        return out

    def _dead(self, a: Ask) -> str:
        late = (self.today - a.exit_date).days if a.exit_date else 0
        if a.stage == "pilot" and a.evidence == "estimate" and late > GRACE_DAYS:
            return f"The pilot's exit date passed {late} days ago and nobody has measured the result."
        p = self.process.get(a.process)
        time = self._share(a) * p.hours * p.rate if p else 0
        full = time * self._counted(a) + a.other_cash
        if full < a.run_cost:
            idle = time - time * self._counted(a)
            return (f"Even if every number is right, {usd(full)} a year counts against {usd(a.run_cost)} a year to run."
                    + (f" The {usd(idle)} of freed time has no cash lever." if idle >= 1 else ""))
        return ""

    def _rules(self, required: list[int], out: list[int]) -> np.ndarray:
        ok = self.whole.copy()
        for i in range(self.n):
            if i in required:
                ok &= self.has[i]
            elif i in out or self.blockers[i] or self.dead[i]:
                ok &= ~self.has[i]
        for i in out:
            ok &= ~self.has[i]
        return ok

    def room(self, r: str) -> float:
        return float(getattr(self.g.capacity, r))

    def fits(self, skip: str = "") -> np.ndarray:
        ok = np.ones(1 << self.n, dtype=bool)
        for r in RESOURCES:
            if r != skip:
                ok &= self.loads[r] <= self.room(r) + 1e-6
        return ok

    def pick(self, mask: np.ndarray, value: np.ndarray | None = None) -> int | None:
        """The best set; on a tie the one that asks for fewer days, then the earlier on the agenda."""
        value = self.value if value is None else value
        where = np.flatnonzero(mask)
        if not len(where):
            return None
        where = where[value[where] == value[where].max()]
        return int(where[self.days[where] == self.days[where].min()][0])

    def best(self) -> int | None:
        return self.pick(self.rules & self.fits())

    def allowed(self, s: int) -> bool:
        return bool(self.rules[s])

    def load(self, s: int) -> dict:
        return {r: float(self.loads[r][s]) for r in RESOURCES}

    def members(self, s: int) -> list[int]:
        return [i for i in range(self.n) if s >> i & 1]

    def ids(self, members) -> list[str]:
        return [self.asks[i].id for i in members]

    def called(self, members) -> str:
        return names([self.asks[i].name for i in members])

    # ---- what would change the answer

    def next_extra(self, r: str, plan: int) -> dict:
        """The smallest increase of one resource that buys a better plan."""
        where = np.flatnonzero(self.rules & self.fits(skip=r) & (self.loads[r] > self.room(r) + 1e-6)
                               & (self.value > self.value[plan]))
        if not len(where):
            return {"next_extra": None, "next_gain": 0, "next_in": [], "next_out": []}
        load = self.loads[r][where].min()
        s = self.pick(self.rules & self.fits(skip=r) & (self.loads[r] <= load + 1e-6))
        return {"next_extra": float(np.ceil(load - self.room(r) - 1e-6)),
                "next_gain": float(self.value[s] - self.value[plan]) / 100,
                "next_in": self.ids(i for i in self.members(s) if not plan >> i & 1),
                "next_out": self.ids(i for i in self.members(plan) if not s >> i & 1)}

    def gets_in(self, i: int) -> list[dict]:
        """For each resource alone, the least extra at which the best plan includes this ask."""
        out = []
        for r in RESOURCES:
            where = np.flatnonzero(self.rules & self.fits(skip=r))
            where = where[np.argsort(self.loads[r][where], kind="stable")]
            load, value, mine = self.loads[r][where], self.value[where], self.has[i][where]
            with_it = np.maximum.accumulate(np.where(mine, value, IMPOSSIBLE))
            without = np.maximum.accumulate(np.where(mine, IMPOSSIBLE, value))
            last = np.append(load[1:] > load[:-1], True)  # judge a load only once every set of that size is in
            good = np.flatnonzero(last & (with_it > without) & (load > self.room(r) + 1e-6))
            if len(good):
                out.append({"resource": r, "extra": float(np.ceil(load[good[0]] - self.room(r) - 1e-6))})
        return out

    def same_plan_range(self, plan: int) -> list[int]:
        now = round(self.g.policy.estimate)
        fits = self.rules & self.fits()

        def same(w):
            return self.pick(fits, self.score(w)) == plan
        low = high = now
        for w in range(now - 1 - (now - 1) % 5, -1, -5):
            if not same(w):
                break
            low = w
        for w in range(now + 5 - now % 5, 101, 5):
            if not same(w):
                break
            high = w
        return [low, high]

    def by_claim(self) -> dict:
        """What the usual way gives: must-do work, then down the list by claimed benefit until nothing fits."""
        taken = list(self.required_base)

        def fits(ms):
            return all(self.loads[r][sum(1 << i for i in ms)] <= self.room(r) + 1e-6 for r in RESOURCES)
        for i in sorted(range(self.n), key=lambda i: (-self.asks[i].claimed, i)):
            if i not in taken and self.asks[i].claimed > 0 and fits([*taken, i]):
                taken.append(i)
        taken.sort()
        stuck = [i for i in taken if any(d not in taken for d in self._closure([i]))]
        working = self.explain([i for i in taken if i not in stuck])
        net = sum(v["net"] for v in working.values()) - sum(self.asks[i].cost for i in stuck)
        return {"funded": self.ids(taken), "stuck": self.ids(stuck), "net": net,
                "stands": sum(v["stands"] for v in working.values()),
                "claimed": sum(self.asks[i].claimed for i in taken)}


EVIDENCE = {"measured": "measured against a baseline", "no_baseline": "measured, but with no baseline from before",
            "estimate": "an estimate"}


def _needed_by(d: Desk, i: int, members: list[int]) -> list[int]:
    return [j for j in members if j != i and i in d._closure([j])]


def _twin(d: Desk, i: int, members: list[int]) -> int | None:
    a = d.asks[i]
    if not (a.capability and a.process):
        return None
    return next((j for j in members if j != i and d.asks[j].process == a.process
                 and d.asks[j].capability.lower() == a.capability.lower()), None)


def _shares(a: Ask, b: Ask) -> bool:
    return a.id != b.id and bool((a.cash_source and a.cash_source.lower() == b.cash_source.lower())
                                 or (a.process and a.process == b.process))


def _funded(d: Desk, i: int, members: list[int], v: dict, base: int | None) -> dict:
    a = d.asks[i]
    needed = _needed_by(d, i, members)
    step = STEP[a.stage] if v["worth"] or a.stage != "idea" else "start the work"
    follow = f"{a.owner or a.sponsor or 'The sponsor'} can {step}."
    if a.stage == "idea" and v["worth"]:
        follow += " Take the baseline before the pilot starts and set its exit date."
    if a.must_do:
        why = f"Must be done: {a.must_do}."
    elif a.id in d.g.force and not (base is not None and base >> i & 1):
        promised = getattr(d.g, "recorded", None) and d.g.recorded.decisions.get(a.id) == "fund"
        why = "Kept in because it was promised." if promised else "Put in by choice, not by the desk."
        if d.dead[i]:
            why += f" {d.dead[i]}"
        elif d.blockers[i]:
            why += f" By the desk's rules it would wait: {names(d.blockers[i])}."
        elif v["stands"]:
            why += f" {usd(v['stands'])} a year stands up, {EVIDENCE[a.evidence]}."
        elif needed:
            why += f" {d.called(needed)} cannot start without it."
    elif needed and v["net"] <= 0:
        why = f"It returns {'nothing' if v['stands'] == 0 else 'less than it costs'} itself, " \
              f"but {d.called(needed)} cannot start without it."
    else:
        why = f"{usd(v['stands'])} a year stands up, {EVIDENCE[a.evidence]}."
    if a.evidence == "no_baseline" and v["stands"]:
        follow += " Take a baseline this quarter: only part of the benefit counts without one."
    if not a.owner:
        follow = "Name a business owner first. " + follow
    return {"decision": "fund", "why": why, "next": follow}


def _not_funded(d: Desk, i: int, plan: int, members: list[int], anything: int) -> dict:
    a = d.asks[i]
    who = a.sponsor or "the sponsor"
    if a.id in d.g.out:
        return {"decision": "hold", "why": "Kept out by choice, not by the desk.",
                "next": f"Tell {who} what would bring it back."}
    twin = _twin(d, i, members)
    if twin is not None:
        t = d.asks[twin]
        return {"decision": "merge", "merge_into": t.id,
                "why": f"{t.name} already does this on {a.process.lower()}. The same hours cannot be saved twice.",
                "next": f"{who} moves its users to {t.name} and closes this one."}
    if d.dead[i] and not _needed_by(d, i, range(d.n)):
        saves = f" That ends {usd(a.run_cost)} a year of running cost." if a.stage == "live" and a.run_cost else ""
        return {"decision": "stop", "why": d.dead[i], "next": f"{who} closes it.{saves}"}
    if d.dead[i] or d.blockers[i]:
        todo = [] if a.owner else [f"{who} names a business owner"]
        if a.stage != "idea" and a.evidence == "estimate" and a.claimed + a.other_cash > 0:
            todo.append(f"{a.owner or who} measures the result against a baseline")
        why = d.dead[i] or f"Not ready: {names(d.blockers[i])}."
        return {"decision": "hold", "why": why, "next": f"{names(todo) if todo else who + ' rethinks the case'}. "
                                                        "Then it can come back."}
    stuck = [j for j in d._closure([i]) if j != i and (d.blockers[j] or d.dead[j] or d.asks[j].id in d.g.out)
             and not plan >> j & 1]
    if stuck:
        return {"decision": "hold", "why": f"It cannot start before {d.called(stuck)}, which is not going ahead.",
                "next": f"Settle {d.called(stuck)} first."}
    with_it = d.pick(d.rules & d.fits() & d.has[i])
    forced = None
    if with_it is not None:
        gone = [j for j in members if not with_it >> j & 1]
        forced = {"loses": float(d.value[plan] - d.value[with_it]) / 100, "pushes_out": d.ids(gone),
                  "brings": d.ids(j for j in d.members(with_it) if j != i and not plan >> j & 1)}
    if not anything >> i & 1:
        v = d.explain(sorted({*members, *d._closure([i])}))[i]
        enabled = _needed_by(d, i, range(d.n))
        rivals = [j for j in d.members(anything) if _shares(a, d.asks[j])]
        alone = d._closure([i])
        if rivals and sum(x["net"] for x in d.explain(alone).values()) > 0:
            what = a.cash_source or a.process
            them = names(sorted({d.asks[j].sponsor for j in rivals} - {""}) or ["them"])
            return {"decision": "hold", "if_forced": forced, "gets_in": [],
                    "why": f"It overlaps with {d.called(rivals)} on {what}. With every team free the desk would "
                           f"fund {'that' if len(rivals) == 1 else 'those'} and not this one.",
                    "next": f"{who} settles with {them} which one goes ahead."}
        if v["stands"] == 0 and a.claimed == 0:
            why = f"It returns nothing itself, and {d.called(enabled)} " \
                  f"{'is' if len(enabled) == 1 else 'are'} not worth enough to carry it." if enabled \
                else "It claims no benefit and nothing on this agenda needs it."
        else:
            why = f"It does not pay yet, even with every team free: {usd(v['stands'])} stands up against " \
                  f"{usd(v['run'] + v['cost'])} of first-year cost."
        return {"decision": "hold", "why": why, "if_forced": forced, "gets_in": [],
                "next": f"{who} brings better evidence or a cheaper step."}
    gets = d.gets_in(i)
    short = [r for r in RESOURCES if d.loads[r][plan | 1 << i] > d.room(r) + 1e-6]
    where = names([LABEL[r] for r in short]) if short else "the shared teams"
    users = _needed_by(d, i, d.members(anything))
    lead = f"It only pays together with {d.called(users)}" if users and not a.claimed + a.other_cash \
        else "It is worth doing"
    if forced and forced["pushes_out"]:
        def listed(key):
            return d.called([d.index[x] for x in forced[key]])
        swap = f"push out {listed('pushes_out')}"
        if forced["brings"]:
            swap += f", bring in {listed('brings')}"
        why = f"{lead}, but {where} {'is' if len(short) == 1 else 'are'} full. " \
              f"It would {swap} and lose {usd(forced['loses'])} in the first year."
    else:
        why = f"{lead}, but {where} cannot carry it on top of the plan."
    same = [j for j in members if a.cash_source and a.cash_source.lower() == d.asks[j].cash_source.lower()]
    if same:
        why += f" {d.called(same)} already ends the {a.cash_source}, and that saving counts once."
    comes = min(gets, key=lambda g: (g["resource"] not in short, g["resource"] == "funds", g["extra"]), default=None)
    follow = f"Gets in if {LABEL[comes['resource']]} has {amount(comes['resource'], comes['extra'])} more." \
        if comes else "Bring it back next quarter."
    return {"decision": "hold", "why": why, "next": follow, "if_forced": forced, "gets_in": gets}


def plan(g: Inputs, today: date) -> dict:
    d = Desk(g, today)
    best = d.best()
    everything = d.explain(list(range(d.n)))
    top = {"claimed": sum(v["claimed"] for v in everything.values()),
           "not_in_hours": sum(v["not_in_hours"] for v in everything.values()),
           "no_lever": sum(v["no_lever"] for v in everything.values()),
           "unproven": sum(v["unproven"] for v in everything.values()),
           "alone": sum(v["alone"] for v in everything.values())}
    base = d.pick(d._rules(d.required_base, []) & d.fits())
    if best is None:
        return no_fit(d, everything, top)
    members = d.members(best)
    funded = d.explain(members)
    anything = d.pick(d.rules)
    rows = []
    for i, a in enumerate(d.asks):
        inside = i in funded
        v = funded[i] if inside else d.explain(sorted({*members, *d._closure([i])}))[i]
        verdict = _funded(d, i, members, v, base) if inside else _not_funded(d, i, best, members, anything)
        rows.append({"id": a.id, "name": a.name, "value": v} | {"if_forced": None, "gets_in": []} | verdict)
    alone = sum(v["alone"] for v in funded.values())
    totals = top | {"not_funded": top["alone"] - alone, "twice": sum(v["twice"] for v in funded.values()),
                    "stands_funded": sum(v["stands"] for v in funded.values()),
                    "net_funded": float(d.value[best]) / 100, "cost": sum(v["cost"] for v in funded.values())}
    out = {"status": "ok", "today": today.isoformat(), "asks": rows, "funded": d.ids(members), "totals": totals,
           "resources": [{"resource": r, "label": LABEL[r], "used": float(d.loads[r][best]), "room": d.room(r),
                          "asked": float(d.loads[r][-1])} | d.next_extra(r, best) for r in RESOURCES],
           "by_claim": d.by_claim(), "same_plan_for_estimate": d.same_plan_range(best), "override": None,
           "since": None}
    if (g.force or g.out) and base is not None:
        out["override"] = {"costs": float(d.value[base] - d.value[best]) / 100,
                           "pushed_out": d.ids(j for j in d.members(base) if not best >> j & 1),
                           "came_in": d.ids(j for j in members if not base >> j & 1)}
    if g.recorded:
        out["since"] = since(d, g, best)
    return out


def no_fit(d: Desk, everything: dict, top: dict) -> dict:
    """The work that has to happen does not fit. Say by how much, and which release would clear it."""
    need = sum(1 << i for i in d.required)
    clash = [i for i in d.required if d.asks[i].id in d.g.out]
    short = [{"resource": r, "short": float(np.ceil(d.loads[r][need] - d.room(r) - 1e-6))} for r in RESOURCES
             if d.loads[r][need] > d.room(r) + 1e-6]
    let_go = []
    for x in d.g.force:
        rest = d._closure([i for i, a in enumerate(d.asks) if a.must_do or (a.id in d.g.force and a.id != x)])
        s = sum(1 << i for i in rest)
        if all(d.loads[r][s] <= d.room(r) + 1e-6 for r in RESOURCES) and not any(d.asks[i].id in d.g.out for i in rest):
            let_go.append(x)
    conflict = ""
    if clash:
        users = [j for j in d.required if any(c != j and c in d._closure([j]) for c in clash)]
        conflict = f"{d.called(clash)} is kept out, but {d.called(users)} cannot start without it."
    return {"status": "no_fit", "today": d.today.isoformat(), "funded": [], "conflict": conflict, "shortages": short,
            "let_go": let_go, "required": d.ids(d.required), "totals": top,
            "asks": [{"id": a.id, "name": a.name, "value": everything[i], "decision": "none", "if_forced": None,
                      "gets_in": [], "why": "Has to be in the plan." if i in d.required else "Waits for a plan.",
                      "next": ""} for i, a in enumerate(d.asks)],
            "resources": [{"resource": r, "label": LABEL[r], "used": float(d.loads[r][need]), "room": d.room(r),
                           "asked": float(d.loads[r][-1]), "next_extra": None, "next_gain": 0, "next_in": [],
                           "next_out": []} for r in RESOURCES],
            "by_claim": None, "same_plan_for_estimate": None, "override": None, "since": None}


FIELD = {"saving_pct": "saving", "adoption_pct": "adoption", "cash_pct": "cash share", "other_cash": "other cash",
         "cash_source": "cash source", "run_cost": "running cost", "security": "security days", "data": "data days",
         "ai": "AI days", "legal": "legal days", "must_do": "must-do reason", "exit_date": "exit date"}
POLICY = {"no_baseline": "Weight without a baseline", "estimate": "Weight of an estimate",
          "freed_time": "Weight of freed time"}


def causes(then: Agenda, now: Agenda) -> list[str]:
    out = []
    for r in RESOURCES:
        a, b = getattr(then.capacity, r), getattr(now.capacity, r)
        if a != b:
            out.append(f"{LABEL[r]}: {usd(a) if r == 'funds' else f'{a:g}'} to {amount(r, b)}")
    for k, label in POLICY.items():
        a, b = getattr(then.policy, k), getattr(now.policy, k)
        if a != b:
            out.append(f"{label}: {a:g}% to {b:g}%")
    old, new = {a.id: a for a in then.asks}, {a.id: a for a in now.asks}
    out += [f"{old[i].name} left the agenda" for i in old if i not in new]
    out += [f"{new[i].name} is new on the agenda" for i in new if i not in old]
    for i in new:
        if i in old and old[i] != new[i]:
            changed = [FIELD.get(k, k) for k in type(new[i]).model_fields if getattr(old[i], k) != getattr(new[i], k)]
            out.append(f"{new[i].name}: {names(changed)} changed")
    before = {p.name: p for p in then.processes}
    out += [f"{p.name}: hours or rate changed" for p in now.processes if p.name in before and before[p.name] != p]
    for key, words in (("force", "put in by you"), ("out", "kept out by you")):
        a, b = set(getattr(then, key)), set(getattr(now, key))
        for lead, moved in ((words, b - a), (f"no longer {words}", a - b)):
            if moved & new.keys():
                out.append(f"{lead}: {names([a.name for a in now.asks if a.id in moved])}")
    return out


def since(d: Desk, g: Inputs, best: int) -> dict:
    promised = [d.index[i] for i, x in g.recorded.decisions.items() if x == "fund" and i in d.index]
    mask = sum(1 << i for i in promised)
    broken = [i for i in promised if not best >> i & 1]
    lost = np.zeros(1 << d.n, dtype=np.int64)
    for i in promised:
        lost += ~d.has[i]
    ok = d.rules & d.fits()
    kept = d.pick(ok & (lost == lost[ok].min()))
    fewest = None
    if lost[kept] < len(broken):
        gone = [i for i in promised if not kept >> i & 1]
        fewest = {"broken": d.ids(gone), "keep": d.ids(i for i in promised if kept >> i & 1),
                  "costs": float(d.value[best] - d.value[kept]) / 100}
    return {"causes": causes(g.recorded.inputs, g), "broken": d.ids(broken),
            "added": d.ids(i for i in d.members(best) if i not in promised), "fewest": fewest,
            "overshoot": [{"resource": r, "short": float(np.ceil(d.loads[r][mask] - d.room(r) - 1e-6))}
                          for r in RESOURCES if d.loads[r][mask] > d.room(r) + 1e-6]}
