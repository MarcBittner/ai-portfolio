"""Builds the registry once and runs the nightly batch."""

from __future__ import annotations

from functools import lru_cache

from . import data, features, model, scenarios, serving

BASE = ("hops", "max_cvss", "exposed_creds")


@lru_cache(maxsize=1)
def world():
    events, examples = data.build()
    train_ex, test_ex = examples[:1000], examples[1000:]
    reg = [
        model.release("v1", "baseline: three scan features", events, train_ex, test_ex, BASE),
        model.release("v2", "adds identity, asset class and detection features", events,
                      train_ex, test_ex, features.NAMES),
        model.release("v3", "same features, joined against the current-state table", events,
                      train_ex, test_ex, features.NAMES, point_in_time=False),
    ]
    return {"events": events, "train": train_ex, "test": test_ex,
            "registry": {m["version"]: m for m in reg},
            "reference": features.join(events, train_ex),
            "served": features.join(events, test_ex)}


def canary(candidate: str, percent: int = 25) -> dict:
    w = world()
    return serving.canary_run(w["registry"]["v1"], w["registry"][candidate], w["served"], percent)


@lru_cache(maxsize=8)
def nightly(name: str) -> dict:
    w = world()
    events, examples = scenarios.batch(name)
    rows = features.join(events, examples)
    table = features.monitor(w["reference"], rows)
    broken = [t for t in table if t["status"] in ("range", "stale")]
    return {
        "scenario": name, "title": scenarios.SCENARIOS[name]["title"], "rows": len(rows),
        "features": table,
        "action": "quarantine" if broken else "publish",
        "reason": ("hard contract broken: " + ", ".join(
            f"{t['feature']} ({t['status']})" for t in broken)) if broken
        else "every feature is inside its range and freshness contract",
        "top_paths": [] if broken else serving.rank(w["registry"]["v2"], rows),
    }
