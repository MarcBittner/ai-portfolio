import csv
import io
import re
from dataclasses import asdict, replace

from .baseline import REQUIREMENTS, Requirement
from .cases import CASES
from .receiver import Config

PATHS = ("happy", "unhappy", "safety", "security")
VAGUE = ("quickly", "appropriately", "appropriate", "robust", "user-friendly", "as needed", "fast", "easy", "reliably", "etc")
MEASURE = re.compile(r"\d+(\.\d+)?\s*(ms|s|%|m|dbm|hz|v)(?![a-z])", re.I)
TIMED = re.compile(r"\b(send|respond|stop|record|raise|open|report|transmit)", re.I)


def lint(text: str) -> list[str]:
    low = text.lower()
    found = []
    if " shall " not in f" {low} ":
        found.append("No 'shall': it does not read as a binding requirement.")
    vague = [w for w in VAGUE if re.search(rf"\b{w}\b", low)]
    if vague:
        found.append(f"Not testable: '{', '.join(vague)}' has no pass/fail line.")
    if TIMED.search(low) and not MEASURE.search(low) and not re.search(r"\b(stopped state|reject|ignore)\b", low):
        found.append("No measurable limit (time, distance, level) for the behaviour.")
    if low.count(" shall ") > 1 or re.search(r"\band (shall|handle)\b", low):
        found.append("More than one behaviour: split it so each can pass or fail on its own.")
    return found


def run_cases(cfg: Config) -> dict[str, dict]:
    out = {}
    for c in CASES:
        ok, detail = c.run(cfg)
        out[c.id] = {"id": c.id, "title": c.title, "covers": list(c.covers), "passed": ok, "detail": detail}
    return out


def status(req: Requirement, results: dict[str, dict]) -> tuple[str, list[str]]:
    mine = [r for r in results.values() if req.id in r["covers"]]
    if not mine:
        return "no test", []
    return ("verified" if all(r["passed"] for r in mine) else "failing"), [r["id"] for r in mine]


def matrix(cfg: Config | None = None) -> dict:
    results = run_cases(cfg or Config())
    rows = []
    for req in REQUIREMENTS:
        state, tests = status(req, results)
        rows.append({**asdict(req), "status": state, "tests": tests, "findings": lint(req.text)})
    gaps = []
    for feature in dict.fromkeys(r.feature for r in REQUIREMENTS):
        have = {r.path for r in REQUIREMENTS if r.feature == feature}
        gaps += [f"Feature '{feature}' has no {p} requirement." for p in PATHS if p not in have]
    verified = sum(r["status"] == "verified" for r in rows)
    return {"rows": rows, "results": list(results.values()), "gaps": gaps, "verified": verified, "total": len(rows)}


def to_csv(data: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "feature", "path", "domains", "requirement", "test_cases", "status"])
    for r in data["rows"]:
        w.writerow([r["id"], r["feature"], r["path"], " ".join(r["domains"]), r["text"], " ".join(r["tests"]), r["status"]])
    return buf.getvalue()


def impact(changes: dict) -> dict:
    before, after_cfg = Config(), replace(Config(), **changes)
    changed = [k for k in changes if before.value(k) != after_cfg.value(k)]
    old, new = run_cases(before), run_cases(after_cfg)
    reqs = [r for r in REQUIREMENTS if set(r.params) & set(changed)]
    ids = {r.id for r in reqs}
    broken = [new[k] for k in new if old[k]["passed"] and not new[k]["passed"]]
    ids |= {i for t in broken for i in t["covers"]}
    reqs = [r for r in REQUIREMENTS if r.id in ids]
    return {
        "changed": changed,
        "requirements": [{"id": r.id, "path": r.path, "text": r.text} for r in reqs],
        "domains": sorted({d for r in reqs for d in r.domains}),
        "rerun": [new[c.id] for c in CASES if set(c.covers) & ids],
        "broken": [t["id"] for t in broken],
        "worst_stop_ms": {"before": before.worst_stop_ms, "after": after_cfg.worst_stop_ms},
    }


def trade_study(loss_pct: float, budget_ms: int) -> dict:
    """Heartbeat period and missed-frame limit: stop latency against nuisance stops, assuming independent frame loss."""
    q = loss_pct / 100
    base = Config()
    options = []
    for hb in (25, 50, 100, 200):
        for n in (2, 3, 4, 5, 6):
            cfg = replace(base, heartbeat_ms=hb, missed_limit=n)
            per_hour = (3_600_000 / hb) * (1 - q) * q**n
            options.append({
                "heartbeat_ms": hb, "missed_limit": n, "worst_stop_ms": cfg.worst_stop_ms,
                "nuisance_stops_per_hour": per_hour, "frames_per_s": 1000 // hb, "meets_budget": cfg.worst_stop_ms <= budget_ms,
            })
    fits = [o for o in options if o["meets_budget"]]
    # Under one nuisance stop per 100 hours, prefer the least airtime.
    quiet = [o for o in fits if o["nuisance_stops_per_hour"] <= 0.01]
    if quiet:
        pick = min(quiet, key=lambda o: (o["frames_per_s"], o["worst_stop_ms"]))
        why = "meets the stop budget, under one nuisance stop per 100 hours, with the least radio airtime"
    elif fits:
        pick = min(fits, key=lambda o: o["nuisance_stops_per_hour"])
        why = "meets the stop budget with the fewest nuisance stops; no option gets under one per 100 hours"
    else:
        pick, why = None, "no option meets the stop budget"
    return {"options": options, "recommended": pick, "why": why}
