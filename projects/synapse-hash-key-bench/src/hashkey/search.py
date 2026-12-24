"""What the week costs under a set of designs, and which tables are worth rebuilding."""
from __future__ import annotations

import itertools

from .model import Design
from .planner import Plan, Stats, plan
from .warehouse import candidates, size_gb

WORTH = 0.01  # a further rebuild has to save this share of today's cost


class Week:
    def __init__(self, stats: list[Stats], runs: list[int], loads: dict[str, int], move_factor: float) -> None:
        self.stats, self.runs, self.loads, self.move_factor = stats, runs, loads, move_factor
        self._plans: dict[tuple, Plan] = {}

    def plan(self, i: int, designs: dict[str, Design]) -> Plan:
        key = (i, *(designs[t] for t in self.stats[i].query.tables))
        if key not in self._plans:
            self._plans[key] = plan(self.stats[i], designs, self.move_factor)
        return self._plans[key]

    def copying(self, designs: dict[str, Design]) -> float:
        """Each load makes the copies of a replicated table stale, and all of them are built again."""
        return sum(self.loads[t] * size_gb(t) * self.move_factor for t, d in designs.items() if d.kind == "REPLICATE")

    def cost(self, designs: dict[str, Design]) -> float:
        return self.copying(designs) + sum(r * self.plan(i, designs).cost for i, r in enumerate(self.runs))


def ladder(week: Week, today: dict[str, Design]) -> list[dict]:
    """The best designs with no rebuild, one, two and so on. Each table more has to save enough; two may only pay together."""
    options = candidates()
    names = list(options)
    best: dict[int, tuple[float, dict[str, Design]]] = {}
    for choice in itertools.product(*(options[n] for n in names)):
        designs = dict(zip(names, choice, strict=True))
        changes = sum(designs[n] != today[n] for n in names)
        cost = week.cost(designs)
        if changes not in best or cost < best[changes][0] - 1e-9:
            best[changes] = (cost, designs)
    now = week.cost(today)
    rungs = [{"cost": now, "designs": today, "changed": []}]
    for changes in range(1, len(names) + 1):
        if changes not in best:
            break
        cost, designs = best[changes]
        more = changes - len(rungs[-1]["changed"])
        if rungs[-1]["cost"] - cost < max(WORTH * now * more, 1e-9):
            continue
        rungs.append({"cost": cost, "designs": designs, "changed": [n for n in names if designs[n] != today[n]]})
    return rungs
