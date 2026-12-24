"""Which changes to fund. Tries the combinations of the ready-made fixes and measures each one again."""

from dataclasses import dataclass, field
from itertools import product

from .fixes import Fix, applied
from .verdict import Outcome, Result, measure

EXACT_LIMIT = 120_000  # combinations times recovery steps, about two seconds of work
SUBSET_LIMIT = 6


@dataclass(frozen=True)
class Choice:
    fixes: tuple[Fix, ...]
    outcomes: tuple[Outcome, ...]
    days: float
    usd: float

    @property
    def rescue(self) -> int:
        return -sum(o.verdict == "never" for o in self.outcomes)

    @property
    def value(self) -> tuple[int, float, int]:
        """First no product whose data is gone for good, then contract value kept, then promises kept."""
        kept = [o for o in self.outcomes if o.verdict == "kept"]
        return self.rescue, sum(o.promise.contract_usd_per_year for o in kept), len(kept)


@dataclass
class Plan:
    best: Choice
    now: Choice
    exact: bool
    tried: int
    without: dict[str, Choice] = field(default_factory=dict)
    next_up: Choice | None = None
    everything: Choice | None = None
    more_people: Choice | None = None


class Planner:
    """Measures each combination once, so that a changed budget needs no new measuring."""

    def __init__(self, result: Result, fixes: list[Fix], people: int):
        self.result, self.people = result, people
        self.groups: dict[str, list[Fix]] = {}
        for fix in fixes:
            self.groups.setdefault(fix.group, []).append(fix)
        self.known: dict[frozenset[str], Choice] = {}
        size = 1
        for group in self.groups.values():
            size *= len(group) + 1
        self.exact = size * max(len(result.steps), 1) <= EXACT_LIMIT
        if self.exact:
            for picked in product(*[[None, *group] for group in self.groups.values()]):
                self.measure([f for f in picked if f])
        else:
            self._search()

    def measure(self, fixes: list[Fix], people: int | None = None) -> Choice:
        key = frozenset(f.id for f in fixes)
        if people is None and key in self.known:
            return self.known[key]
        facts = applied(self.result.facts, fixes)
        outcomes, _ = measure(facts, self.result.cluster, self.result.settings, people or self.people)
        choice = Choice(tuple(fixes), tuple(outcomes), sum(f.days for f in fixes), sum(f.usd for f in fixes))
        if people is None:
            self.known[key] = choice
        return choice

    def _search(self) -> None:
        """Too many combinations: for each set of goals, start with every fix and give up what is not needed."""
        self.measure([])
        strongest = [group[-1] for group in self.groups.values()]
        full = self.measure(strongest)
        reachable = [i for i, o in enumerate(full.outcomes) if o.verdict == "kept"]
        reachable.sort(key=lambda i: -full.outcomes[i].promise.contract_usd_per_year)
        head, tail = reachable[:SUBSET_LIMIT], reachable[SUBSET_LIMIT:]
        for picks in product([False, True], repeat=len(head)):
            goals = [i for i, on in zip(head, picks, strict=True) if on] + (tail if all(picks) else [])
            for rescue in (full.rescue, min(full.rescue, self.measure([]).rescue)):
                self._give_up(strongest, goals, rescue)

    def _give_up(self, fixes: list[Fix], goals: list[int], rescue: int) -> None:
        def good(trial: list[Fix]) -> bool:
            found = self.measure(trial)
            return found.rescue >= rescue and all(found.outcomes[i].verdict == "kept" for i in goals)

        kept = list(fixes)
        for fix in sorted(fixes, key=lambda f: (-f.days, -f.usd)):
            others = [f for f in kept if f.group != fix.group]
            for smaller in [None, *[f for f in self.groups[fix.group] if f is not fix]]:
                trial = others + ([smaller] if smaller else [])
                if good(trial):
                    kept = trial
                    break

    def plan(self, days: float, usd: float) -> Plan:
        def price(c: Choice) -> tuple[float, float, tuple[str, ...]]:
            return c.usd, c.days, tuple(sorted(f.id for f in c.fixes))

        every = sorted(self.known.values(), key=price)
        inside = [c for c in every if c.days <= days and c.usd <= usd]
        best = max(inside, key=lambda c: c.value)
        plan = Plan(best, self.measure([]), self.exact, len(self.known))
        for fix in best.fixes:
            plan.without[fix.id] = self.measure([f for f in best.fixes if f is not fix])
        better = [c for c in every if c.value > best.value]
        if better:
            plan.next_up = min(better, key=lambda c: (max(c.days - days, 0), max(c.usd - usd, 0), c.usd, c.days))
        top = max(c.value for c in every)
        plan.everything = min((c for c in every if c.value == top), key=lambda c: (c.days, c.usd))
        plan.more_people = self.measure(list(best.fixes), self.people + 1)
        return plan
