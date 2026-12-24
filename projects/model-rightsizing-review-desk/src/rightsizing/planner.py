"""Pick one setup per product so that GPUs, review hours and outside spend all hold, at the lowest weekly cost."""
from dataclasses import asdict, dataclass, field
from functools import cached_property
from math import inf

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from .evidence import compare, review_hours
from .schema import Group, Product, Review, Setup, key
from .sizing import Size, size

WEEK_HOURS, WEEK_SECONDS = 168, 604_800
READY, SIGNOFF, UNCLEAR, UNTESTED, WORSE, UNFIT, NOT_ALLOWED = (
    "ready", "sign-off", "unclear", "untested", "worse", "unfit", "not allowed")
MAY_SERVE = (READY, SIGNOFF)


class NotSolved(Exception):
    """The solver ran out of time, so the best plan found may not be the cheapest."""


@dataclass
class Assessed:
    index: int
    label: str
    status: str
    reason: str
    hours: int
    hours_for: str
    size: Size | None
    hosted_cost: int
    checks: list[dict] = field(default_factory=list)


@dataclass
class Option:
    id: str
    product: str
    setup: int | None
    place: str  # reserved | rented | outside | wait
    gpus: dict[str, int]
    hours: int
    spend: int
    delay: int
    changed: bool
    status: str

    @property
    def cost(self) -> int:
        return self.spend + self.delay


@dataclass
class Solution:
    options: list[Option]

    @cached_property
    def cost(self) -> int:
        return sum(o.cost for o in self.options)


def group_total(groups: list[Group]) -> Group:
    return Group(name="All cases", passed=sum(g.passed for g in groups), total=sum(g.total for g in groups))


class Desk:
    def __init__(self, review: Review):
        self.r = review
        self.models = {m.id: m for m in review.models}
        self.gpus = {g.id: g for g in review.gpus}
        self.tests = {(t.model, t.precision, t.gpu): t for t in review.load_tests}
        self.assessed = {p.id: [self.assess(p, i) for i in range(len(p.setups))] for p in review.products}
        self.options = {p.id: self.options_for(p) for p in review.products}
        self._unlimited: dict[str, Solution | None] = {}
        self.released: list[dict] = []
        self.holds = self._holds()

    def label(self, s: Setup) -> str:
        m = self.models[s.model]
        parts = [m.name] if m.hosted else [m.name, {"fp16": "16-bit", "fp8": "8-bit", "int4": "4-bit"}[s.precision],
                                           str(s.gpu)]
        return ", ".join(parts + [f"{s.context:,} context"] + (["prompt cache"] if s.cache else []))

    def assess(self, p: Product, i: int) -> Assessed:
        s, ref = p.setups[i], p.setups[0]
        m = self.models[s.model]
        hours, why = review_hours(ref, s, p.tier, self.r.policy, self.r.as_of)
        out = Assessed(i, self.label(s), READY, "", hours, why, None, 0)
        if m.hosted:
            t = p.traffic
            prompt = min(t.prompt, max(s.context - t.output, 1))
            out.hosted_cost = round(t.peak_rps * t.load_factor * WEEK_SECONDS
                                    * (prompt * m.usd_per_m_in + t.output * m.usd_per_m_out) / 1e6)
            if p.data == "customer":
                out.status, out.reason = NOT_ALLOWED, "Customer data may not go to an outside model"
                return out
        else:
            test = self.tests.get((s.model, s.precision, s.gpu))
            if test is None:
                out.status, out.reason = UNTESTED, f"No load test for this model and format on {s.gpu}"
                return out
            out.size = size(m, self.gpus[s.gpu], test, p.traffic, p.first_word_ms, p.gap_ms,
                            1 if p.tier == 1 else 0, s.context, s.cache)
            if out.size.problem:
                out.status, out.reason = UNFIT, out.size.problem[0].upper() + out.size.problem[1:]
                return out
        self._judge(p, s, out)
        if out.status == READY and hours:
            out.status, out.reason = SIGNOFF, f"Tests hold. Needs {hours} h: {why}"
        elif out.status == READY:
            out.reason = "Tests hold" + (", signed off" if why == "signed off" else ", no review needed at this tier")
        return out

    def _judge(self, p: Product, s: Setup, out: Assessed) -> None:
        results = {key(r): r for r in p.results}
        mine, base = results.get(key(s)), results.get(key(p.setups[0]))
        if mine is None or base is None:
            missing = "this setup" if mine is None else "the reference setup"
            out.status, out.reason = UNTESTED, f"No test results for {missing}"
            return
        low = [g for g in mine.groups if 100 * g.passed / g.total < p.floor_pct]
        if low:
            g = low[0]
            out.status = WORSE
            out.reason = f"{g.name}: {100 * g.passed / g.total:.1f}% right, the floor is {p.floor_pct:g}%"
        if mine is base:
            for g in [*mine.groups, mine.guardrail]:
                rate = 100 * g.passed / g.total
                out.checks.append({"name": g.name, "before": rate, "after": rate, "cases": g.total, "verdict": "same"})
            return
        rules, theirs = self.r.policy, {g.name: g for g in mine.groups}
        checks = [compare(group_total(base.groups), group_total(mine.groups), rules.overall_margin),
                  *(compare(b, theirs[b.name], rules.group_margin) for b in base.groups),
                  compare(base.guardrail, mine.guardrail.model_copy(update={"name": base.guardrail.name}),
                          rules.guardrail_margin)]
        out.checks = [asdict(c) for c in checks]
        if low:
            return
        worse, unclear = ([c for c in checks if c.verdict == v] for v in ("worse", "unclear"))
        if worse:
            c = min(worse, key=lambda c: c.change)
            out.status = WORSE
            out.reason = f"{c.name}: {c.before:.1f}% to {c.after:.1f}%, more than the {c.margin:g} points allowed"
        elif unclear:
            beyond = [c for c in unclear if c.more_cases is None]
            c = beyond[0] if beyond else max(unclear, key=lambda c: c.more_cases)
            out.status = UNCLEAR
            out.reason = (f"{c.name}: {-c.change:.1f} points down on {c.cases:,} cases, likely a real loss" if beyond
                          else f"{c.name}: {c.cases:,} cases are too few to tell, run {c.more_cases:,} more on both setups")

    def options_for(self, p: Product, trust: int | None = None) -> list[Option]:
        """Every choice that may count this window. `trust` treats one unproven setup as if its test had passed."""
        out = []
        for a in self.assessed[p.id]:
            if a.status not in MAY_SERVE and a.index != trust:
                continue
            s, changed = p.setups[a.index], a.index != 0

            def add(place, gpus, spend, a=a, changed=changed):
                out.append(Option(f"{key_text(p.setups[a.index])}:{place}", p.id, a.index, place, gpus, a.hours, spend,
                                  0, changed or place != "reserved", a.status))

            if a.size is None:
                add("outside", {}, a.hosted_cost)
            else:
                add("reserved", {s.gpu: a.size.gpus}, 0)
                add("rented", {}, round(a.size.gpus * self.gpus[s.gpu].rent_usd_hour * WEEK_HOURS))
        if p.stage == "launch":
            out.append(Option("wait", p.id, None, "wait", {}, 0, 0, p.value_per_week, False, "wait"))
        return out

    def _holds(self) -> dict[str, str]:
        holds = {}
        for p in self.r.products:
            if not p.hold:
                continue
            if any(o.id == p.hold for o in self.options[p.id]):
                holds[p.id] = p.hold
            else:
                bad = next((a for a in self.assessed[p.id] if p.hold.startswith(key_text(p.setups[a.index]) + ":")), None)
                reason = f"{bad.label}: {bad.reason}." if bad else "It no longer exists."
                self.released.append({"id": p.id, "text": f"{p.name}: your held choice was released. {reason}"})
        return holds

    def capacity(self) -> dict[str, float]:
        return {**{g.id: g.nodes * g.per_node for g in self.r.gpus}, "hours": self.r.limits.review_hours,
                "spend": self.r.limits.outside_spend}

    def solve(self, capacity=None, options=None, holds=None, minimise=None, tidy=False) -> Solution | None:
        """Exact choice by integer programming. Costs are whole dollars, so ties are real ties."""
        capacity = {**self.capacity(), **(capacity or {})}
        options = {**self.options, **(options or {})}
        holds = self.holds if holds is None else holds
        flat = [o for pid, os in options.items() for o in os if holds.get(pid, o.id) == o.id]
        if len({o.product for o in flat}) < len(self.r.products):
            return None
        picks = np.array([[o.product == p.id for o in flat] for p in self.r.products], float)
        rows, limits = [], []
        for name, limit in capacity.items():
            if limit != inf:
                rows.append([usage(o, name) for o in flat])
                limits.append(limit)
        cost = np.array([usage(o, minimise) if minimise else o.cost for o in flat], float)
        constraints = [LinearConstraint(picks, 1, 1)]
        if rows:
            constraints.append(LinearConstraint(np.array(rows, float), -inf, np.array(limits) + 1e-6))
        best = self._milp(flat, cost, constraints)
        if best is None or not tidy:
            return best
        # Among equally cheap plans take the one with the least review work, then the fewest changes,
        # then rent for the lowest risk, then the fewest GPUs.
        tier = {p.id: 4 - p.tier for p in self.r.products}
        effort = np.array([1000 * o.hours + 2000 * (o.changed and o.setup != 0) + 500 * tier[o.product] * (o.place == "rented")
                           + sum(o.gpus.values()) for o in flat], float)
        capped = [*constraints, LinearConstraint(cost[None, :], -inf, best.cost + 0.5)]
        return self._milp(flat, effort, capped) or best

    def without_limit(self, name: str) -> Solution | None:
        """Several products ask the same question, so it is solved once."""
        if name not in self._unlimited:
            self._unlimited[name] = self.solve({name: inf}, tidy=True)
        return self._unlimited[name]

    def _milp(self, flat, objective, constraints) -> Solution | None:
        res = milp(objective, integrality=np.ones(len(flat)), bounds=Bounds(0, 1), constraints=constraints,
                   options={"mip_rel_gap": 0, "time_limit": 5})
        if res.status == 1:
            raise NotSolved
        if res.x is None:
            return None
        return Solution([o for o, x in zip(flat, res.x, strict=True) if x > 0.5])


def key_text(s: Setup) -> str:
    return "/".join([s.model, s.precision, s.gpu or "outside", str(s.context), "cache" if s.cache else "plain"])


def usage(o: Option, name: str) -> float:
    return o.hours if name == "hours" else o.spend if name == "spend" else o.gpus.get(name, 0)
