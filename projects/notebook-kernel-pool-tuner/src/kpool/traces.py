"""Synthetic notebook-kernel demand for one day (1440 minutes), deterministic per trace name."""

import random
from functools import lru_cache

LIGHT = [(256, .55), (512, .25), (1024, .12), (2048, .06), (3072, .02)]
HEAVY = [(512, .2), (1024, .25), (2048, .3), (3072, .2), (4096, .05)]
GAPS = [(1, .3), (2, .2), (3, .15), (5, .12), (8, .1), (12, .06), (20, .04), (35, .02), (50, .01)]

TRACES = {
    "weekday": dict(seed=11, sessions=150, peaks=[(600, 80, .45), (870, 90, .4), (750, 40, .15)], spikes=LIGHT,
                    blurb="Steady working day: a morning and an afternoon peak, mostly small notebooks."),
    "launch_spike": dict(seed=23, sessions=230, peaks=[(600, 22, .7), (900, 90, .3)], spikes=[(256, .35), (512, .3), (1024, .25), (2048, .1)],
                         blurb="A product launch: 70% of sessions start within about 20 minutes of 10:00."),
    "heavy_models": dict(seed=37, sessions=100, peaks=[(640, 100, .6), (900, 80, .4)], spikes=HEAVY,
                         blurb="Data-science week: a third of sessions load 2 to 4 GB of data in one cell."),
}


def _pick(rng: random.Random, table):
    r, acc = rng.random(), 0.0
    for v, w in table:
        acc += w
        if r <= acc:
            return v
    return table[-1][0]


@lru_cache(maxsize=8)
def generate(name: str) -> tuple[dict, ...]:
    t = TRACES[name]
    rng = random.Random(t["seed"])
    out = []
    for i in range(t["sessions"]):
        r, acc, mu, sd = rng.random(), 0.0, t["peaks"][-1][0], t["peaks"][-1][1]
        for m, s, wt in t["peaks"]:
            acc += wt
            if r <= acc:
                mu, sd = m, s
                break
        start = max(0, min(1300, int(rng.gauss(mu, sd))))
        n = rng.randint(4, 18)
        acts, m = [start], start
        for _ in range(n - 1):
            m += _pick(rng, GAPS)
            if m >= 1439:
                break
            acts.append(m)
        out.append({"id": i, "acts": acts, "spike_idx": rng.randint(1, max(1, len(acts) - 1)) if len(acts) > 1 else 0,
                    "spike_mb": _pick(rng, t["spikes"])})
    return tuple(out)
