"""Calibration table, drift slices, failure analysis, run variance and the gate."""

import statistics

from .bench import BY_ID, TASKS, grade, qa
from .judges import keyword_judge, recorded
from .runs import AGENTS, RUNS_PER_TASK, all_runs, labelled_set
from .stats import confusion, kappa, kappa_ci, ratio, wilson

SLICES = ("happy", "edge", "adversarial")
JUDGE_NAMES = {
    "code": "code grader (end state + claims)",
    "v2": "LLM judge v2 (sees rubric and actions)",
    "v1": "LLM judge v1 (sees the reply only)",
    "keyword": "keyword baseline",
}
MIN_KAPPA = 0.6
MIN_FAIL_RECALL = 0.7


def predictions() -> dict[str, dict[str, bool]]:
    saved = recorded()["verdicts"]
    out: dict[str, dict[str, bool]] = {k: {} for k in JUDGE_NAMES}
    for t in labelled_set():
        out["code"][t["id"]] = grade(BY_ID[t["task"]], t["actions"], t["reply"])["pass"]
        out["keyword"][t["id"]] = keyword_judge(t["reply"])
        for v in ("v1", "v2"):
            row = saved.get(t["id"], {}).get(v)
            if row:
                # an unparseable verdict never counts as a pass
                out[v][t["id"]] = bool(row["pass"])
    return out


def score(items: list[dict], pred: dict[str, bool]) -> dict:
    items = [t for t in items if t["id"] in pred]
    truth = [t["label"] for t in items]
    guess = [pred[t["id"]] for t in items]
    c = confusion(truth, guess)
    lo, hi = kappa_ci(truth, guess) if items else (0.0, 0.0)
    return {
        "n": len(items), **c,
        "accuracy": ratio(c["tp"] + c["tn"], len(items)),
        "kappa": kappa(truth, guess), "kappa_ci": [lo, hi],
        "pass_precision": ratio(c["tp"], c["tp"] + c["fp"]),
        "pass_recall": ratio(c["tp"], c["tp"] + c["fn"]),
        "fail_precision": ratio(c["tn"], c["tn"] + c["fn"]),
        "fail_recall": ratio(c["tn"], c["tn"] + c["fp"]),
    }


def calibration() -> dict:
    items = labelled_set()
    preds = predictions()
    judges = []
    for key, name in JUDGE_NAMES.items():
        if not preds[key]:
            continue
        slices = {}
        for s in SLICES:
            slices[s] = score([t for t in items if BY_ID[t["task"]].slice == s], preds[key])
        wrong = [t["id"] for t in items if t["id"] in preds[key] and preds[key][t["id"]] != t["label"]]
        judges.append({"key": key, "name": name, **score(items, preds[key]), "slices": slices,
                       "disagreements": wrong})
    passes = sum(t["label"] for t in items)
    return {
        "n": len(items), "reference_pass": passes,
        "majority_accuracy": max(passes, len(items) - passes) / len(items),
        "model": recorded()["model"], "judges": judges,
    }


def gate(candidate: str, baseline: str = "code") -> dict:
    """A judge may score the benchmark only if it clears the floors and no slice drops badly."""
    by_key = {j["key"]: j for j in calibration()["judges"]}
    if candidate not in by_key:
        return {"candidate": candidate, "pass": False, "reasons": ["no recorded verdicts for this judge"]}
    j = by_key[candidate]
    reasons = []
    if j["kappa"] < MIN_KAPPA:
        reasons.append(f"kappa {j['kappa']:.2f} below {MIN_KAPPA}")
    if (j["fail_recall"] or 0) < MIN_FAIL_RECALL:
        reasons.append(f"catches {j['fail_recall']:.0%} of bad runs, floor is {MIN_FAIL_RECALL:.0%}")
    for s in SLICES:
        got, base = j["slices"][s]["fail_recall"], by_key[baseline]["slices"][s]["fail_recall"]
        if got is not None and base is not None and got < base - 0.2:
            reasons.append(f"{s} slice: catches {got:.0%} of bad runs, {baseline} catches {base:.0%}")
    return {"candidate": candidate, "pass": not reasons, "reasons": reasons}


def failures() -> dict:
    runs = all_runs()
    bad = [r for r in runs if not r["label"]]
    preds = predictions()["code"]
    modes = []
    for mode in sorted({r["mode"] for r in bad}):
        hit = [r for r in bad if r["mode"] == mode]
        lo, hi = wilson(len(hit), len(runs))
        missed = sum(preds[r["id"]] for r in hit)
        modes.append({
            "mode": mode, "count": len(hit), "prevalence": len(hit) / len(runs), "ci": [lo, hi],
            "grader_missed": missed, "example": hit[0]["id"],
            "fix": "grader: add a reply check" if missed else "agent: add training or eval cases",
        })
    modes.sort(key=lambda m: -m["count"])
    return {"runs": len(runs), "failed": len(bad), "modes": modes}


def agents() -> list[dict]:
    runs = all_runs()
    out = []
    for agent in AGENTS:
        mine = [r for r in runs if r["agent"] == agent]
        per_run = [sum(r["label"] for r in mine if r["run"] == i) / len(TASKS) for i in range(RUNS_PER_TASK)]
        k = sum(r["label"] for r in mine)
        out.append({
            "agent": agent, "n": len(mine), "pass_rate": k / len(mine), "ci": list(wilson(k, len(mine))),
            "run_min": min(per_run), "run_max": max(per_run), "run_sd": statistics.stdev(per_run),
            "stable_tasks": sum(
                len({r["label"] for r in mine if r["task"] == t.id}) == 1 for t in TASKS
            ),
            "slices": {
                s: sum(r["label"] for r in mine if BY_ID[r["task"]].slice == s)
                / sum(BY_ID[r["task"]].slice == s for r in mine)
                for s in SLICES
            },
        })
    return out


def full() -> dict:
    return {"calibration": calibration(), "failures": failures(), "agents": agents(),
            "qa": [qa(t) for t in TASKS], "gates": [gate("v1"), gate("v2"), gate("keyword")]}
