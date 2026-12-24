"""The order found step by step has to be as good as the best one found by trying them all."""
import random
from datetime import date
from itertools import permutations

import pytest

from switchoff import plan
from switchoff.files import load


@pytest.mark.parametrize("seed", range(25))
def test_no_order_is_better(seed):
    rng = random.Random(seed)
    names = [f"dw.t{i}" for i in range(8)]
    catalog = "table,size_gb,area\n" + "\n".join(f"{t},{rng.randint(0, 3000)},X" for t in names)
    readers = [f"R{i}" for i in range(5)]
    log = "month,who,kind,runs,statement\n" + "\n".join(
        f"2026-01,{r},reader,1,SELECT * FROM {t}" for r in readers for t in rng.sample(names, rng.randint(1, 5)))
    p = plan.build(load(catalog, "-- job: j\nINSERT INTO dw.t0 SELECT * FROM dw.t1", log), plan.Terms(
        date(2027, 1, 4), date(2027, 6, 1), 1, 1000, 0, 0, 2, 0))

    def double_work(order):
        done, total = set(), 0.0
        for i, r in enumerate(order):
            later = {t for x in order[i:] for t in p.needs[x]}
            days = 2 + sum(p.item_days(x) for x in set(p.needs[r]) - done)
            total += len({t for t in done & later if t in p.e.tables}) * days
            done |= set(p.needs[r])
        return total / 5

    assert p.both_sides == pytest.approx(min(map(double_work, permutations(readers))))
