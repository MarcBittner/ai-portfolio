"""The plan against the ranking on the made-up quarters. `python -m defpick.count` rewrites the stored result."""

import json
import statistics

from defpick import generator
from defpick.engine import Engine
from defpick.model import DATA

# Smaller differences than this do not show in a figure with two decimals.
MORE = 0.01


def compare() -> list[dict]:
    parts: dict = {name: [] for name in generator.OVERLAPS}
    worse: dict = dict.fromkeys(parts, 0)
    for number in range(generator.QUARTERS):
        data = generator.quarter(number)
        engine = Engine(data)
        gap = engine.loss(engine.ranking()) - engine.loss(engine.best())
        parts[data["overlap"]].append(gap)
        worse[data["overlap"]] += gap < -1e-9
    out = []
    for name, gaps in parts.items():
        more = [g for g in gaps if g > MORE]
        out.append({"overlap": name, "quarters": len(gaps), "ranking_left_more": len(more),
                    "middle": round(statistics.median(more), 2) if more else 0.0,
                    "ranking_as_good": len(gaps) - len(more), "plan_worse": worse[name]})
    return out


if __name__ == "__main__":
    (DATA / "count.json").write_text(json.dumps(compare(), indent=1) + "\n")
