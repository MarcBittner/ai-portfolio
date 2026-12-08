"""Deterministic tuning search over a rule, scored on one replay.

Exclusions are limited to low-cardinality fields (asn, role): per-address or per-account allowlists would
fit the replay and fail on the next one.
"""

import copy

from detlab import rules
from detlab.telemetry import Replay

EXCLUDABLE = ("asn", "role")
DISTINCT_FIELDS = ("actor", "ip", "target", "tenant")
SUM_STEPS = (100_000, 1_000_000, 10_000_000, 100_000_000)
DISTINCT_STEPS = (3, 5, 10, 20)


def _candidates(rule: dict, alerts: list[dict], rp: Replay) -> list[tuple[str, dict]]:
    out: list[tuple[str, dict]] = []
    bad = [a for a in alerts if a["verdict"] != "attack"]
    seen = {(c["field"], c["value"]) for c in rule["where"] if c["op"] == "ne"}
    for field_ in EXCLUDABLE:
        for a in bad:
            vals = {rp.con.execute(f"SELECT {field_} FROM events WHERE id=?", (i,)).fetchone()[0] for i in a["events"]}
            if len(vals) == 1:
                (v,) = vals
                if (field_, v) not in seen:
                    seen.add((field_, v))
                    r = copy.deepcopy(rule)
                    r["where"].append({"field": field_, "op": "ne", "value": v})
                    out.append((f"exclude {field_} = {v}", r))
    cur = (rule.get("min_distinct") or {}).get("n", 0)
    for f in DISTINCT_FIELDS:
        for n in DISTINCT_STEPS:
            if n > cur:
                r = copy.deepcopy(rule)
                r["min_distinct"] = {"field": f, "n": n}
                out.append((f"require at least {n} distinct {f} values", r))
    cur = (rule.get("min_sum") or {}).get("n", 0)
    for n in SUM_STEPS:
        if n > cur:
            r = copy.deepcopy(rule)
            r["min_sum"] = {"field": "bytes", "n": n}
            out.append((f"require at least {n:,} bytes in the window", r))
    for k in (4, 12):
        r = copy.deepcopy(rule)
        r["window_s"] = min(rule["window_s"] * k, rules.MAX_WINDOW)
        out.append((f"widen the window to {r['window_s']} s", r))
    for k in (2, 4, 8):
        r = copy.deepcopy(rule)
        r["min_count"] = rule["min_count"] * k
        out.append((f"raise the count threshold to {r['min_count']}", r))
    return [(d, r) for d, r in out if not rules.validate(r)]


def tune(rule: dict, threat: str, rp: Replay, max_steps: int = 4) -> dict:
    """Greedy: each step takes the edit with the best F1 that loses no recall; stops when nothing improves."""
    cur = rules.normalise(rule)
    bt = rules.backtest(cur, rp, threat)
    first = rules.summary(bt)
    steps = []
    for _ in range(max_steps):
        if bt["precision"] == 1.0:
            break
        best = None
        for idx, (desc, cand) in enumerate(_candidates(cur, bt["alert_list"], rp)):
            cb = rules.backtest(cand, rp, threat)
            if cb["recall"] < bt["recall"] or cb["f1"] <= bt["f1"]:
                continue
            key = (cb["f1"], -cb["alerts"], -idx)
            if best is None or key > best[0]:
                best = (key, desc, cand, cb)
        if best is None:
            break
        _, desc, cur, nb = best
        steps.append({"edit": desc, "precision": [bt["precision"], nb["precision"]],
                      "recall": [bt["recall"], nb["recall"]], "alerts": [bt["alerts"], nb["alerts"]]})
        bt = nb
    return {"rule": cur, "steps": steps, "before": first, "after": rules.summary(bt)}
