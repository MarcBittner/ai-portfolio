"""Release gate: a candidate replaces production only if no quality measure falls and it stays inside budget."""
import time

from . import db, draft, models

QUALITY = [("caught", "Faults caught"), ("quiet", "Healthy machines left alone"), ("mode", "Failure mode correct"),
           ("history", "Right past job in top 4")]
BUDGET = [("p95_ms", "Draft time, 95th percentile (ms)", 250.0), ("tokens", "Prompt size per draft (approx. tokens)", 400.0)]


def evaluate(c, version: str) -> dict:
    v = models.VERSIONS[version]
    faults = caught = healthy = quiet = right = found_right = 0
    times, tokens = [], []
    for case in c.execute("SELECT * FROM eval_case ORDER BY id").fetchall():
        change, now, label = case["features"], case["absolute"], case["label"]
        alert = v["detect"](change, now)
        if label == "normal":
            healthy += 1
            quiet += not alert
            continue
        faults += 1
        caught += alert
        started = time.perf_counter()
        mode, _ = v["classify"](change, now)
        found = db.search(c, v["search"], models.symptoms(change), case["kind"])
        machine = {"id": "test", "name": case["kind"], "change": change, "now": now}
        order = draft.build(machine, version, found)
        times.append((time.perf_counter() - started) * 1000)
        tokens.append(len(draft.SYSTEM + draft.prompt_for(order, found)) / 4)
        right += mode == label
        found_right += any(o["mode"] == label for o in found)
    times.sort()
    return {"caught": caught / faults, "quiet": quiet / healthy, "mode": right / faults, "history": found_right / faults,
            "p95_ms": round(times[int(0.95 * (len(times) - 1))], 1), "tokens": round(sum(tokens) / len(tokens)),
            "cases": faults + healthy}


def gate(c, candidate: str) -> dict:
    current = db.production(c)
    was, new = evaluate(c, current), evaluate(c, candidate)
    rows = [{"name": name, "production": was[k], "candidate": new[k], "percent": True,
             "passed": new[k] >= was[k] - 0.01} for k, name in QUALITY]
    rows += [{"name": name, "production": was[k], "candidate": new[k], "percent": False, "passed": new[k] <= limit,
              "limit": limit} for k, name, limit in BUDGET]
    return {"production": current, "candidate": candidate, "cases": new["cases"], "rows": rows,
            "passed": all(r["passed"] for r in rows)}
