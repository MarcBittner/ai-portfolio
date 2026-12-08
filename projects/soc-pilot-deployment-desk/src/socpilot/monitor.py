"""Model monitoring: weekly quality and input health against analyst dispositions."""

import math

from socpilot import data, features, rules

WEEKS = 4
REGRESSION_FROM = 3


def _drop_tickets(a: dict) -> dict:
    return {**a, "events": [e for e in a["events"] if e["source"] != "change-mgmt"]}


def week(i: int) -> dict:
    alerts = data.heldout(n_per=5, seed=100 + i)
    broken = i >= REGRESSION_FROM
    tp = fp = fn = tn = esc = miss = 0
    scores = []
    for a in alerts:
        a = _drop_tickets(a) if broken else a
        f = features.extract(a)
        total, _ = rules.score(f)
        v = rules.verdict(total, f)
        scores.append(total)
        miss += bool(rules.missing(f))
        esc += v == rules.ESC
        pred = v == rules.MAL
        real = a["truth"] == "malicious"
        tp += pred and real
        fp += pred and not real
        fn += (not pred) and real
        tn += (not pred) and (not real)
    n = len(alerts)
    return {"week": i, "alerts": n, "precision": round(tp / (tp + fp), 2) if tp + fp else 1.0, "recall": round(tp / (tp + fn), 2) if tp + fn else 1.0,
            "needs_analyst_rate": round(esc / n, 2), "missing_input_rate": round(miss / n, 2), "mean_score": round(math.fsum(scores) / n, 1)}


def report() -> dict:
    rows = [week(i) for i in range(1, WEEKS + 1)]
    base = rows[0]
    alarms = []
    for r in rows[1:]:
        if r["missing_input_rate"] - base["missing_input_rate"] > 0.05:
            alarms.append({"week": r["week"], "kind": "input", "text": f"{int(r['missing_input_rate'] * 100)}% of alerts lack the change-ticket field (week 1: {int(base['missing_input_rate'] * 100)}%): the log parser changed."})
        if r["needs_analyst_rate"] - base["needs_analyst_rate"] > 0.10:
            alarms.append({"week": r["week"], "kind": "output", "text": f"analyst queue grew from {int(base['needs_analyst_rate'] * 100)}% to {int(r['needs_analyst_rate'] * 100)}% of alerts."})
    return {"weeks": rows, "alarms": alarms, "action": "Fix the field mapping for change-management events; do not retrain: the rules and the model are unchanged." if alarms else "No action."}
