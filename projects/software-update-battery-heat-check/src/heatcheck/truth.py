"""The 40 made-up updates and what is really true in each. Written before any comparison exists.

`python -m heatcheck.truth` writes truth.json. The first 20 may be used to choose settings,
the other 20 only to count mistakes.
"""

import json
from pathlib import Path

import numpy as np

PATH = Path(__file__).with_name("truth.json")

PLANTED = {  # ten kinds of update that do make fast-charging or other drives at least 2 degrees warmer
    "on long drives": {"rise_long": 5.5, "rise_local": 0.4},
    "on long drives, smaller": {"rise_long": 4.2, "rise_local": 0.6},
    "on every fast charge": {"rise_long": 3.2, "rise_local": 3.2},
    "on every fast charge, just over the limit": {"rise_long": 2.4, "rise_local": 2.4},
    "on drives without fast charging": {"rise_other": 2.8},
    "on all drives": {"rise_long": 3.0, "rise_local": 3.0, "rise_other": 3.0},
    "large, on long drives": {"rise_long": 8.0, "rise_local": 1.0},
    "on few cars": {"rise_long": 3.5, "rise_local": 3.5, "cars": 70, "share_updated": 0.2},
    "on a medium fleet": {"rise_long": 5.0, "rise_local": 1.0, "cars": 250, "share_updated": 0.3},
    "only on uploads more than three days late": {"rise_very_late_only": 12.0},
}
NOT_PLANTED = {  # ten kinds with no such rise from the software
    "nothing": {},
    "nothing, another fleet": {},
    "a rise under the limit": {"rise_long": 1.0, "rise_local": 0.8, "rise_other": 0.5},
    "a rise under the limit on long drives": {"rise_long": 2.2, "rise_local": 0.2},
    "update given out with no order by region": {"warm_first": False},
    "nothing, on few cars": {"cars": 70, "share_updated": 0.2},
    "nothing, on a medium fleet": {"cars": 250, "share_updated": 0.3},
    "nothing, most cars updated": {"share_updated": 0.8},
    "nothing, few cars updated": {"share_updated": 0.1},
    "chargers changed in the region updated first": {"chargers_changed": 5.0},
}


def updates():
    rng = np.random.default_rng(2026)
    out = []
    for half in ("tune", "count"):
        batch = []
        for planted, kinds in ((True, PLANTED), (False, NOT_PLANTED)):
            for kind, plan in kinds.items():
                batch.append({"half": half, "planted": planted, "kind": kind, "plan": {"cars": 500, **plan}})
        for i in rng.permutation(len(batch)):
            out.append({**batch[i], "seed": int(rng.integers(1000, 2**31))})
    return out


if __name__ == "__main__":
    PATH.write_text(json.dumps(updates(), indent=1) + "\n")
