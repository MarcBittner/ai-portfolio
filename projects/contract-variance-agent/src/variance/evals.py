"""Experiment bench: each arm is scored in dollars against the generating terms over many synthetic health systems."""

import math
import random
import sys
from functools import lru_cache

from .agent import ARMS, assess
from .data import AREAS, generate, true_variance


def score_world(world, arm: str, extra: dict | None = None) -> dict:
    out = {a: {"tp": 0, "fp": 0, "fn": 0, "found": [], "false": [], "missed": []} for a in AREAS}
    for line in world.lines:
        truth = true_variance(world.terms[line.code], line)
        got = assess(world, line, arm, extra)["variance"]
        s = out[line.area]
        right = got and truth and abs(got - truth) < 1
        if right:
            s["tp"] += 1
            s["found"].append(truth)
            continue
        if got:
            s["fp"] += 1
            s["false"].append(got)
        if truth:
            s["fn"] += 1
            s["missed"].append(truth)
    return out


def net(score: dict) -> float:
    return math.fsum(v for s in score.values() for v in s["found"]) - math.fsum(
        v for s in score.values() for v in s["false"]
    )


def bootstrap_ci(diffs: list[float], seed: int = 1, reps: int = 2000) -> tuple[float, float]:
    rng = random.Random(seed)
    means = sorted(math.fsum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(reps))
    return round(means[int(0.025 * reps)]), round(means[int(0.975 * reps)])


@lru_cache(maxsize=4)
def experiment(worlds: int = 40) -> dict:
    nets: dict[str, list[float]] = {a: [] for a in ARMS}
    tally = {a: {area: {"tp": 0, "fp": 0, "fn": 0, "found": [], "false": [], "missed": []} for area in AREAS} for a in ARMS}
    for seed in range(100, 100 + worlds):
        w = generate(seed)
        for arm in ARMS:
            s = score_world(w, arm)
            nets[arm].append(net(s))
            for area, v in s.items():
                for k, x in v.items():
                    tally[arm][area][k] += x
    arms = []
    prev = None
    for arm, title in ARMS.items():
        rows = {}
        for area, v in tally[arm].items():
            rows[area] = {
                "precision": round(v["tp"] / (v["tp"] + v["fp"]), 3) if v["tp"] + v["fp"] else None,
                "recall": round(v["tp"] / (v["tp"] + v["fn"]), 3) if v["tp"] + v["fn"] else None,
                "found": round(math.fsum(v["found"]) / worlds),
                "false": round(math.fsum(v["false"]) / worlds),
                "missed": round(math.fsum(v["missed"]) / worlds),
            }
        entry = {"arm": arm, "title": title, "net": round(math.fsum(nets[arm]) / worlds), "areas": rows}
        if prev:
            diffs = [b - a for a, b in zip(nets[prev], nets[arm], strict=True)]
            entry["vs_previous"] = {"mean": round(math.fsum(diffs) / worlds), "ci95": bootstrap_ci(diffs)}
        arms.append(entry)
        prev = arm
    return {"worlds": worlds, "arms": arms}


def gate(report: dict) -> list[str]:
    by = {a["arm"]: a for a in report["arms"]}
    failures = []
    for area, row in by["C"]["areas"].items():
        if row["precision"] is None or row["precision"] < 0.99:
            failures.append(f"{area}: precision {row['precision']} below 0.99")
        if row["recall"] is None or row["recall"] < 0.6:
            failures.append(f"{area}: recall {row['recall']} below 0.60")
    if by["C"]["vs_previous"]["ci95"][0] <= 0:
        failures.append("arm C does not beat arm B")
    return failures


def main() -> int:
    report = experiment()
    for a in report["arms"]:
        print(f"{a['arm']} {a['title']}: net ${a['net']:,} per system  {a.get('vs_previous', '')}")
        for area, r in a["areas"].items():
            print(
                f"    {area:13} precision {r['precision']} recall {r['recall']} found ${r['found']:,} "
                f"false ${r['false']:,} missed ${r['missed']:,}"
            )
    failures = gate(report)
    print("GATE", "PASS" if not failures else "FAIL " + "; ".join(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
