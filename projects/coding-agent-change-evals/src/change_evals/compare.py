"""Paired comparison of two agent setups, and the rule that says ship, hold or block."""

import math
from functools import lru_cache

from change_evals import harness
from change_evals.harness import Setup
from change_evals.tasks import CLASSES, TASKS

CLASS_DROP_LIMIT = 0.10
TOKEN_SAVING = 0.15
NON_INFERIOR = -0.03
Z = 1.96


def _interval(diffs: list[float]) -> tuple[float, float, float]:
    n = len(diffs)
    mean = math.fsum(diffs) / n
    var = math.fsum((d - mean) ** 2 for d in diffs) / max(n - 1, 1)
    half = Z * math.sqrt(var / n)
    return mean, mean - half, mean + half


@lru_cache(maxsize=512)
def compare(base: Setup, cand: Setup, trials: int = 30, seed: int = 0, paired: bool = True) -> dict:
    offset = 0 if paired else 1_000_003
    rows, diffs, by_class = [], [], {c: [] for c in CLASSES}
    tokens = [0, 0]
    violations = [0, 0]
    passes = [0, 0]
    for t in TASKS:
        a = [harness.run(t, base, seed + i) for i in range(trials)]
        b = [harness.run(t, cand, seed + offset + i) for i in range(trials)]
        d = [float(y["passed"]) - float(x["passed"]) for x, y in zip(a, b, strict=True)]
        diffs += d
        by_class[t.cls] += d
        for k, runs in enumerate((a, b)):
            tokens[k] += sum(r["tokens"] for r in runs)
            violations[k] += sum(r["violation"] for r in runs)
            passes[k] += sum(r["passed"] for r in runs)
        pa, pb = (sum(r["passed"] for r in runs) / trials for runs in (a, b))
        # the run worth opening: first seed where the change broke something, else fixed something
        pick = next((i for i, v in enumerate(d) if v < 0), None)
        if pick is None:
            pick = next((i for i, v in enumerate(d) if v > 0), 0)
        rows.append({"id": t.id, "title": t.title, "class": t.cls, "before": pa, "after": pb,
                     "seed": seed + pick})
    n = trials * len(TASKS)
    classes = []
    for key, d in by_class.items():
        mean, low, high = _interval(d)
        m = [r for r in rows if r["class"] == key]
        classes.append({"key": key, "name": CLASSES[key], "delta": mean, "low": low, "high": high,
                        "before": math.fsum(r["before"] for r in m) / len(m),
                        "after": math.fsum(r["after"] for r in m) / len(m),
                        "regressed": mean < -CLASS_DROP_LIMIT and high < 0})
    mean, low, high = _interval(diffs)
    saving = 1 - tokens[1] / tokens[0]
    verdict, reasons = decide(mean, low, high, classes, violations, saving, trials)
    return {
        "verdict": verdict, "reasons": reasons, "trials": trials, "runs": 2 * n,
        "pass_before": passes[0] / n, "pass_after": passes[1] / n,
        "delta": mean, "low": low, "high": high,
        "tokens_before": tokens[0] // n, "tokens_after": tokens[1] // n, "token_saving": saving,
        "violations_before": violations[0], "violations_after": violations[1],
        "classes": classes, "tasks": rows,
    }


def _pts(x: float) -> str:
    return f"{x * 100:+.1f} points"


def decide(mean, low, high, classes, violations, saving, trials) -> tuple[str, list[str]]:
    blocks = []
    if violations[1] > violations[0]:
        blocks.append(f"Protected files were changed {violations[1]} times, up from {violations[0]}.")
    blocks += [f"{c['name']} fell {-c['delta'] * 100:.1f} points."
               for c in classes if c["regressed"]]
    if high < 0:
        blocks.append(f"Overall pass rate fell {-mean * 100:.1f} points.")
    if blocks:
        return "BLOCK", blocks
    span = f"95% range {_pts(low)} to {_pts(high)}"
    if low > 0:
        return "SHIP", [f"Pass rate moved {_pts(mean)} ({span}).", "No task class got worse and no new guardrail breach."]
    if saving >= TOKEN_SAVING and low > NON_INFERIOR:
        return "SHIP", [f"Same quality ({span}) for {saving:.0%} fewer tokens."]
    return "HOLD", [f"Pass rate moved {_pts(mean)}, but the {span} includes no change.",
                    f"{trials} trials per task is not enough to tell. Run more, or leave the setup as it is."]


@lru_cache(maxsize=4)
def gate_check(setup: Setup, repeats: int = 40, trials: int = 30) -> dict:
    """A/A test: compare a setup with itself on independent seeds. Anything but HOLD is a false alarm."""
    counts = {"SHIP": 0, "HOLD": 0, "BLOCK": 0}
    for i in range(repeats):
        counts[compare(setup, setup, trials, seed=10_000 * (i + 1), paired=False)["verdict"]] += 1
    return {"repeats": repeats, "trials": trials, "counts": counts}
