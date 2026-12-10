"""SLOs, burn rates, diagnosis and the fix each diagnosis proposes. Code decides; no model here."""
from .pipeline import BASE_WORKERS, MINUTES, Hour, simulate, workers_needed

FRESH_LIMIT_S = 300
COST_TARGET = 0.030
SLOS = {
    "freshness": ("Documents processed within 5 minutes of the change", .95),
    "success": ("Agent runs that finish without error", .99),
    "integrity": ("Graph rows written exactly once", .999),
    "cost": ("Documents under the $0.030 cost ceiling", .95),
}
FIXES = {
    "bad_release": ("rollback_release", "Roll the extraction prompt back from v8 to v7"),
    "backlog": ("scale_workers", f"Scale the worker pool from {BASE_WORKERS} to {BASE_WORKERS * 4}"),
    "duplicate_writes": ("idempotency_key", "Enforce the idempotency key on graph writes and backfill duplicates"),
}
CAUSES = {
    "bad_release": "A prompt release made every extraction several times more expensive",
    "backlog": "Document volume outgrew the worker pool",
    "duplicate_writes": "Redelivered messages are being written twice",
    "healthy": "Nothing needs action",
}


def slo_table(hour: Hour) -> list[dict]:
    runs = hour.runs
    total = len(runs) or 1
    stuck = hour.minutes[-1]["queue"] if hour.minutes[-1]["oldest_wait_min"] >= 5 else 0
    writes = sum(r.written for r in runs) or 1
    repeated = len([r for r in runs if r.written]) - len({r.doc for r in runs if r.written})
    bad = {
        "freshness": (sum(r.wait_s + r.work_s > FRESH_LIMIT_S for r in runs) + stuck) / (total + stuck),
        "success": sum(r.status != "ok" for r in runs) / total,
        "integrity": (repeated if "idempotency_key" not in hour.fixes else 0) / writes,
        "cost": sum(r.cost > COST_TARGET for r in runs) / total,
    }
    out = []
    for key, (label, target) in SLOS.items():
        burn = bad[key] / (1 - target)
        out.append({"id": key, "label": label, "target": target, "actual": round(1 - bad[key], 4),
                    "burn": round(burn, 1), "state": "breach" if burn > 1 else "ok"})
    return out


def summary(hour: Hour) -> dict:
    cost = sum(r.cost for r in hour.runs)
    docs = len({r.doc for r in hour.runs}) or 1
    return {"documents": docs, "runs": len(hour.runs), "total_cost": round(cost, 2),
            "cost_per_document": round(cost / docs, 4),
            "peak_queue": max(m["queue"] for m in hour.minutes),
            "duplicate_rows": hour.duplicate_rows,
            "savings_reported": hour.savings_reported, "savings_true": hour.savings_true}


def diagnose(hour: Hour) -> dict:
    mins = hour.minutes
    base_cost = sum(m["cost_per_doc"] for m in mins[:10]) / 10
    found = None
    for i in range(10, MINUTES):
        window = mins[i - 4:i + 1]
        repeats = sum(r.delivery > 1 and r.written for r in hour.runs if r.finished == i)
        cost = sum(m["cost_per_doc"] for m in window) / 5
        if repeats:
            found = ("duplicate_writes", i)
        elif cost > 1.5 * base_cost:
            found = ("bad_release", i)
        elif all(m["oldest_wait_min"] >= 4 for m in window[-2:]):
            found = ("backlog", i)
        if found:
            break
    cause, minute = found or ("healthy", None)
    evidence = []

    def add(text):
        evidence.append({"id": f"E{len(evidence) + 1}", "text": text})

    after = mins[minute:] if minute is not None else mins
    cost_after = sum(m["cost_per_doc"] for m in after) / len(after)
    s = summary(hour)
    errors = sum(r.status != "ok" for r in hour.runs)
    if cause == "bad_release":
        first = next(m["minute"] for m in mins if m["release"] == "v8")
        add(f"Prompt release v8 went live at minute {first}")
        add(f"Cost per document moved from ${base_cost:.4f} to ${cost_after:.4f}")
        add(f"Only {errors} of {s['runs']} runs errored, so an error-rate alert stays quiet")
    elif cause == "backlog":
        peak = max(m["arrived"] for m in mins)
        work = sum(r.work_s for r in hour.runs) / len(hour.runs)
        add(f"Arrivals peaked at {peak} documents a minute against a normal {mins[0]['arrived']}")
        add(f"The queue reached {s['peak_queue']} messages")
        add(f"At {work:.0f} seconds a document, the peak needs {workers_needed(peak, work)} workers; the pool has {BASE_WORKERS}")
    elif cause == "duplicate_writes":
        again = sum(r.delivery > 1 for r in hour.runs)
        add(f"{again} runs were redeliveries of a message already processed")
        add(f"The graph holds {s['duplicate_rows']} duplicate rows")
        add(f"Savings reported ${s['savings_reported']:,.0f}, savings supported by source documents ${s['savings_true']:,.0f}")
    else:
        add(f"The queue never passed {s['peak_queue']} messages")
        add(f"Cost per document averaged ${s['cost_per_document']:.4f}")
        add(f"{errors} of {s['runs']} runs errored")
    fix = FIXES.get(cause)
    return {"cause": cause, "title": CAUSES[cause], "alert_minute": minute, "evidence": evidence,
            "fix": {"id": fix[0], "label": fix[1]} if fix else None}


def after_fix(scenario: str, seed: int = 7) -> tuple[Hour, Hour, dict]:
    before = simulate(scenario, seed)
    d = diagnose(before)
    if not d["fix"]:
        raise ValueError("nothing to fix")
    # Five minutes between the alert and an approved change.
    after = simulate(scenario, seed, frozenset({d["fix"]["id"]}), d["alert_minute"] + 5)
    return before, after, d
