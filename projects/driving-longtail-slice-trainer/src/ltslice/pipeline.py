"""Three training recipes over the same skewed log set, evaluated on a slice-stratified test set."""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from . import data, evaluate, model

RECIPES = {
    "baseline": "Train on the logs as collected (about 98% ordinary driving).",
    "reweight": "Same logs, each slice weighted by 1 / its size, so rare slices count as much as common ones.",
    "mine_and_reweight": "Mine 200 more clips for each tail slice from the fleet archive, then reweight.",
}


def _cat(a: data.Scenes, b: data.Scenes) -> data.Scenes:
    return data.Scenes(*[np.concatenate([getattr(a, f), getattr(b, f)]) for f in ("x", "action", "gap_2s", "slice_id", "raw")])


@lru_cache(maxsize=1)
def test_set() -> data.Scenes:
    return data.test_set()


@lru_cache(maxsize=1)
def train_set() -> data.Scenes:
    return data.train_set()


@lru_cache(maxsize=8)
def run(recipe: str) -> dict:
    if recipe not in RECIPES:
        raise KeyError(recipe)
    tr = train_set()
    if recipe == "baseline":
        net = model.fit(tr, np.ones(len(tr.action)))
        used = tr
    else:
        used = tr
        if recipe == "mine_and_reweight":
            used = _cat(tr, data.make([0, 0, 200, 200, 200, 200], 123))
        net = model.fit(used, model.balanced_weights(used.slice_id, 1.0))
    metrics = evaluate.per_slice(net, test_set())
    counts = np.bincount(used.slice_id, minlength=len(data.SLICES)).tolist()
    return {
        "recipe": recipe,
        "what": RECIPES[recipe],
        "train_counts": dict(zip(data.SLICES, counts, strict=True)),
        "metrics": metrics,
        "net": net,
    }


def public(r: dict) -> dict:
    return {k: v for k, v in r.items() if k != "net"}


def compare(recipe: str) -> dict:
    base, new = run("baseline"), run(recipe)
    checks = evaluate.gate(base["metrics"], new["metrics"])
    return {**public(new), "baseline_overall": base["metrics"]["overall"]["accuracy"], "gate": checks, "ship": all(c["pass"] for c in checks)}


def failures(recipe: str, slice_name: str, limit: int = 5) -> list[dict]:
    net, te = run(recipe)["net"], test_set()
    si = data.SLICES.index(slice_name)
    pred, gap = net.predict(te.x)
    bad = [i for i in range(len(pred)) if te.slice_id[i] == si and pred[i] != te.action[i]]
    bad.sort(key=lambda i: (te.action[i] != 2, -abs(te.raw[i][1])))
    return [
        {
            "scene": data.describe(te.raw[i]),
            "truth": data.ACTIONS[te.action[i]],
            "model": data.ACTIONS[pred[i]],
            "gap_in_2s_true_m": round(float(te.gap_2s[i] * 100), 1),
            "gap_in_2s_model_m": round(float(gap[i] * 100), 1),
        }
        for i in bad[:limit]
    ]


def board(recipe: str) -> dict:
    c = compare(recipe)
    m = c["metrics"]
    tasks = []
    for name in data.TAIL:
        s = m[name]
        if s["brake_recall"] is not None and s["brake_recall"] < evaluate.GATES["tail_brake_recall_min"]:
            tasks.append({"slice": name, "owner": "policy engineer", "task": f"{s['missed_brakes']} missed brakes of {s['n']}: inspect the failure list, add a hard-negative set, re-run the gate", "severity": 1 - s["brake_recall"]})
        if s["world_mae_m"] > evaluate.GATES["world_mae_tail_max_m"]:
            tasks.append({"slice": name, "owner": "world-model engineer", "task": f"2 s gap forecast off by {s['world_mae_m']} m: add a cut-in motion term and re-fit", "severity": s["world_mae_m"] / 10})
        if c["train_counts"][name] < 200:
            tasks.append({"slice": name, "owner": "data engineer", "task": f"only {c['train_counts'][name]} training clips: mine more from the archive and re-balance", "severity": 0.5 - c["train_counts"][name] / 1000})
    tasks.sort(key=lambda t: -t["severity"])
    for t in tasks:
        t["severity"] = round(t["severity"], 2)
    return {"recipe": recipe, "ship": c["ship"], "tasks": tasks}
