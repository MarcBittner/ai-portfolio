import json
import sys

from socpilot import data, rules, triage

GATE = {"precision": 0.9, "recall": 0.9, "min_beat_baseline": 0.15}


def _pr(rows: list[tuple[bool, bool]]) -> dict:
    tp = sum(1 for p, t in rows if p and t)
    fp = sum(1 for p, t in rows if p and not t)
    fn = sum(1 for p, t in rows if not p and t)
    return {"precision": round(tp / (tp + fp), 2) if tp + fp else 1.0, "recall": round(tp / (tp + fn), 2) if tp + fn else 1.0, "tp": tp, "fp": fp, "fn": fn}


def run() -> dict:
    alerts = data.guided() + data.heldout()
    base, mine, per, esc = [], [], {}, 0
    for a in alerts:
        r = triage.triage(a)
        truth = a["truth"] == "malicious"
        base.append((r["baseline"] == rules.MAL, truth))
        mine.append((r["verdict"] == rules.MAL, truth))
        esc += r["verdict"] == rules.ESC
        row = per.setdefault(a["scenario"], {"n": 0, "correct": 0, "truth": a["truth"]})
        row["n"] += 1
        row["correct"] += (r["verdict"] == rules.MAL) == truth and r["verdict"] != rules.ESC
    b, m = _pr(base), _pr(mine)
    f1 = lambda x: 2 * x["precision"] * x["recall"] / (x["precision"] + x["recall"]) if x["precision"] + x["recall"] else 0  # noqa: E731
    passed = m["precision"] >= GATE["precision"] and m["recall"] >= GATE["recall"] and f1(m) - f1(b) >= GATE["min_beat_baseline"]
    return {"n": len(alerts), "baseline": b, "pipeline": m, "needs_analyst": esc, "per_scenario": per, "gate": GATE, "pass": passed}


if __name__ == "__main__":
    res = run()
    print(json.dumps(res, indent=2))
    sys.exit(0 if res["pass"] else 1)
