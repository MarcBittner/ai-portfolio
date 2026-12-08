"""Code-only tuner: the cheapest grid policy the simulator passes. Also the yardstick for a model proposal."""
import itertools
from dataclasses import asdict
from functools import lru_cache

from gamefleet import sim

GRID = {
    "target_util": (0.6, 0.7, 0.8),
    "headroom_pct": (0, 15),
    "scale_up_step_pct": (25, 100),
    "rollout_batch_pct": (5, 10, 20),
    "drain_deadline_min": (55, 75),
    "min_pods": (40, 80),
}


@lru_cache(maxsize=8)
def best(scenario: str) -> dict:
    keys = list(GRID)
    top = None
    tried = 0
    for vals in itertools.product(*GRID.values()):
        pol = sim.Policy(**dict(zip(keys, vals, strict=True)))
        r = sim.run(scenario, pol)
        tried += 1
        if r["pass"] and (top is None or r["metrics"]["pod_minutes"] < top[1]["metrics"]["pod_minutes"]):
            top = (pol, r)
    if top is None:
        return {"tried": tried, "found": False}
    return {"tried": tried, "found": True, "policy": asdict(top[0]), "result": top[1]}
