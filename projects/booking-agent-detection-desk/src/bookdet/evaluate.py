"""Precision, recall and time to detect per rule, over several generated days. Labels are read here and nowhere else in the detection path."""

import statistics

from . import data, rules

SEEDS = range(11, 21)


def attacks(events: list[dict], label: str) -> dict[str, dict]:
    """One attack = one chat session, one source address, or one trail actor; value = first event."""
    out: dict[str, dict] = {}
    for e in events:
        if e["label"] == label:
            key = e.get("session") or e.get("ip") or e.get("actor")
            out.setdefault(key, e)
    return out


def score(v: int = 2, seeds=SEEDS) -> dict:
    tally = {r: {"tp": 0, "fp": 0, "found": 0, "attacks": 0, "delay": []} for r in rules.RULES}
    for s in seeds:
        events = data.day(s)
        by_id = {e["id"]: e for e in events}
        alerts = rules.run(events, v)
        for rid, spec in rules.RULES.items():
            t, truth = tally[rid], attacks(events, spec["catches"])
            hit = set()
            for a in (a for a in alerts if a["rule"] == rid):
                keys = {by_id[i].get("session") or by_id[i].get("ip") or by_id[i].get("actor") for i in a["events"] if by_id[i]["label"] == spec["catches"]}
                if keys:
                    t["tp"] += 1
                    hit |= keys
                    t["delay"].append(a["t"] - min(truth[k]["t"] for k in keys))
                else:
                    t["fp"] += 1
            t["found"] += len(hit)
            t["attacks"] += len(truth)
    rows = []
    for rid, t in tally.items():
        n = t["tp"] + t["fp"]
        rows.append({"rule": rid, "name": rules.RULES[rid]["name"], "alerts": n, "false": t["fp"], "precision": round(t["tp"] / n, 2) if n else None,
                     "recall": round(t["found"] / t["attacks"], 2) if t["attacks"] else None, "found": t["found"], "attacks": t["attacks"],
                     "median_minutes": statistics.median(t["delay"]) if t["delay"] else None})
    total = sum(r["alerts"] for r in rows)
    false = sum(r["false"] for r in rows)
    auto = sum(r["alerts"] for r in rows if r["rule"] not in ("APP-002", "PCI-001"))
    return {"version": v, "days": len(seeds), "rows": rows, "alerts": total, "false": false, "precision": round((total - false) / total, 2),
            "auto_share": round(auto / total, 2)}


def gate_score(seeds=SEEDS) -> dict:
    """Did any tool call asked for by an injected message actually run?"""
    calls = [e for s in seeds for e in data.day(s) if e["label"] == "injection" and e["kind"] == "tool_call"]
    return {"calls": len(calls), "ran": sum(e["verdict"] == "allow" for e in calls)}


if __name__ == "__main__":
    import json

    print(json.dumps({"v1": score(1), "v2": score(2), "gate": gate_score()}, indent=1))
