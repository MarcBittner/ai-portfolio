"""Evaluation over the ticket set: accuracy by week, unseen-vocabulary drift, cost and latency, and the alerts a production workflow carries."""

import sqlite3
import statistics

from lakehouse_agent import agent

ACC_FLOOR = 0.85
WRONG_LIMIT = 0.03
OOV_LIMIT = 0.12
BASELINE_WEEKS = 2


def evaluate(db: sqlite3.Connection, rules: dict) -> dict:
    tickets = [dict(r) for r in db.execute("SELECT * FROM silver.tickets ORDER BY ticket_id")]
    baseline = set().union(*(agent.words(t["text"]) for t in tickets if t["week"] <= BASELINE_WEEKS))
    weeks: dict[int, dict] = {}
    runs = []
    for t in tickets:
        r = agent.run(db, t, rules)
        o = agent.outcome(rules, t, r)
        runs.append({**r, "outcome": o, "week": t["week"], "true_category": t["true_category"], "text": t["text"]})
        w = weeks.setdefault(t["week"], {"week": t["week"], "n": 0, "correct": 0, "wrong": 0, "missed": 0, "oov": 0, "lat": [], "cost": 0.0})
        w["n"] += 1
        w[o] += 1
        w["cost"] += r["cost_usd_est"]
        w["lat"].append(r["latency_ms"])
        if agent.words(t["text"]) - baseline:
            w["oov"] += 1
    series = []
    for w in weeks.values():
        series.append({"week": w["week"], "tickets": w["n"], "accuracy": round(w["correct"] / w["n"], 3), "wrong_resolutions": w["wrong"], "missed": w["missed"],
                       "wrong_rate": round(w["wrong"] / w["n"], 3), "unseen_rate": round(w["oov"] / w["n"], 3),
                       "p50_latency_ms": round(statistics.median(w["lat"]), 3), "cost_usd_est": round(w["cost"], 5)})
    series.sort(key=lambda s: s["week"])
    alerts = []
    for s in series:
        if s["accuracy"] < ACC_FLOOR:
            alerts.append({"week": s["week"], "kind": "accuracy", "message": f"Week {s['week']} accuracy {s['accuracy']:.0%} is under the {ACC_FLOOR:.0%} floor."})
        if s["wrong_rate"] > WRONG_LIMIT:
            alerts.append({"week": s["week"], "kind": "wrong_resolution", "message": f"{s['wrong_resolutions']} tickets were closed with the wrong answer in week {s['week']}."})
        if s["unseen_rate"] > OOV_LIMIT:
            alerts.append({"week": s["week"], "kind": "drift", "message": f"{s['unseen_rate']:.0%} of week {s['week']} tickets use words never seen in the first {BASELINE_WEEKS} weeks."})
    wrong_texts = sorted({r["text"] for r in runs if r["outcome"] == "wrong"})
    n = len(runs)
    return {"agent_version": runs[0]["agent_version"], "weeks": series, "alerts": alerts, "wrong_examples": wrong_texts[:3],
            "totals": {"tickets": n, "accuracy": round(sum(r["outcome"] == "correct" for r in runs) / n, 3),
                       "cost_usd_est": round(sum(r["cost_usd_est"] for r in runs), 5), "baseline_vocabulary": len(baseline)},
            "thresholds": {"accuracy_floor": ACC_FLOOR, "wrong_resolution_rate": WRONG_LIMIT, "unseen_rate": OOV_LIMIT}, "runs": runs}


def gate(before: dict, after: dict) -> dict:
    """A rule change ships only if no week got worse than before and the alerts shrank."""
    worse = [a["week"] for a, b in zip(after["weeks"], before["weeks"], strict=True) if a["accuracy"] < b["accuracy"]]
    ok = not worse and len(after["alerts"]) < len(before["alerts"])
    return {"pass": ok, "regressed_weeks": worse, "alerts_before": len(before["alerts"]), "alerts_after": len(after["alerts"])}
