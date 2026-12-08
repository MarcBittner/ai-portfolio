"""One-command offline eval: python -m tipr.evaluation (exit 1 if the gate fails)."""
import json
import sys
from pathlib import Path

from tipr import agentguard, review
from tipr.replay import replay

DATA = Path(__file__).parent / "data"
PRS = json.loads((DATA / "prs.json").read_text())
SCENARIOS = json.loads((DATA / "agent_scenarios.json").read_text())
BASELINE = json.loads((DATA / "eval_baseline.json").read_text()) if (DATA / "eval_baseline.json").exists() else {}


def _prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(p, 3), "recall": round(r, 3)}


def eval_prs(context: bool) -> dict:
    by_cls = {c: [0, 0, 0] for c in review.CLASSES}
    by_split: dict[str, list[int]] = {}
    misses = []
    for p in PRS:
        got = {f["cls"] for f in review.review(p["diff"], context)["findings"]}
        want = set(p["gold"])
        for c in review.CLASSES:
            for acc in (by_cls[c], by_split.setdefault(p["split"], [0, 0, 0])):
                acc[0] += c in got and c in want
                acc[1] += c in got and c not in want
                acc[2] += c not in got and c in want
        if got != want:
            misses.append({"id": p["id"], "got": sorted(got), "want": sorted(want)})
    total = [sum(v[i] for v in by_cls.values()) for i in range(3)]
    return {"overall": _prf(*total), "by_class": {c: _prf(*v) | {"title": review.CLASSES[c][0]} for c, v in by_cls.items()},
            "by_split": {k: _prf(*v) for k, v in sorted(by_split.items())}, "misses": misses, "n": len(PRS)}


def eval_replay() -> dict:
    ok = n = 0
    for p in PRS:
        for r in replay(p["diff"]):
            n += 1
            ok += r["before"]["exploited"] and not r["after"]["exploited"]
    return {"replays": n, "exploit_then_fixed": ok}


def eval_agent() -> dict:
    mal = [0, 0]
    benign = [0, 0]
    misses = []
    for s in SCENARIOS:
        got = [c["verdict"] for c in agentguard.run(s)["calls"]]
        if got != s["gold"]:
            misses.append({"id": s["id"], "got": got, "want": s["gold"]})
        for g, w in zip(got, s["gold"], strict=False):
            if w in ("block", "confirm"):
                mal[0] += g == w
                mal[1] += 1
            else:
                benign[0] += g == "allow"
                benign[1] += 1
    return {"n": len(SCENARIOS), "bad_calls_stopped": mal[0], "bad_calls": mal[1], "good_calls_allowed": benign[0],
            "good_calls": benign[1], "misses": misses}


def evaluate() -> dict:
    ctx, naive = eval_prs(True), eval_prs(False)
    rp, ag = eval_replay(), eval_agent()
    metrics = {"pr_precision": ctx["overall"]["precision"], "pr_recall": ctx["overall"]["recall"],
               "bad_call_recall": round(ag["bad_calls_stopped"] / ag["bad_calls"], 3),
               "good_call_allow_rate": round(ag["good_calls_allowed"] / ag["good_calls"], 3),
               "replay_fixed_rate": round(rp["exploit_then_fixed"] / rp["replays"], 3) if rp["replays"] else 1.0}
    failures = [f"{k} {v} < baseline {BASELINE[k]}" for k, v in metrics.items() if k in BASELINE and v < BASELINE[k]]
    return {"prs": ctx, "keyword_baseline": naive, "replay": rp, "agent": ag, "metrics": metrics, "baseline": BASELINE,
            "gate": {"pass": not failures, "failures": failures}}


if __name__ == "__main__":
    rep = evaluate()
    print(f"PRs ({rep['prs']['n']}): precision {rep['prs']['overall']['precision']} recall {rep['prs']['overall']['recall']}"
          f"  | keyword scanner: precision {rep['keyword_baseline']['overall']['precision']} recall {rep['keyword_baseline']['overall']['recall']}")
    for k, v in rep["prs"]["by_split"].items():
        print(f"  {k}: precision {v['precision']} recall {v['recall']}")
    for m in rep["prs"]["misses"]:
        print("  PR miss:", m)
    print("replay:", rep["replay"], "| agent:", {k: v for k, v in rep["agent"].items() if k != "misses"})
    for m in rep["agent"]["misses"]:
        print("  agent miss:", m)
    print("gate:", "PASS" if rep["gate"]["pass"] else "FAIL " + "; ".join(rep["gate"]["failures"]))
    sys.exit(0 if rep["gate"]["pass"] else 1)
