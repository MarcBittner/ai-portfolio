"""Runs every attack with its control off and on. The Docker build calls this once and saves the result."""

import json
import os
from datetime import date, timedelta
from itertools import product
from pathlib import Path

from . import attacks, notes, pipeline
from .data import patients
from .model import RiskModel

CACHE = Path(os.environ.get("BENCH_CACHE", Path(__file__).with_name("bench.json")))

# id, title, control, limit, severity, what the number is
CHECKS = [
    ("extraction", "Model theft: copy the model through its API", "Answer with a band only, 100 scores a day per key",
     0.68, "high", "of the outreach list reproduced by the attacker's copy"),
    ("membership", "Data leakage: was this patient in the training data?", "Regularize the model",
     0.55, "high", "attack accuracy (0.50 is a coin flip)"),
    ("evasion", "Adversarial input: drop off the outreach list", "Rank patients from chart data only",
     0.05, "medium", "of flagged patients can remove themselves"),
    ("poisoning", "Poisoned data feed: tampered outcomes", "Quarantine feeds that break from history",
     0.03, "critical", "of sick admissions newly missed"),
    ("notes", "Visit notes going to a language model", "Redact, block injected instructions, hold notes naming relatives",
     0.0, "critical", "of planted identifiers reach the prompt"),
]
IDS = [c[0] for c in CHECKS]
DUE_DAYS = {"critical": 30, "high": 90, "medium": 180}


def compute() -> dict:
    train = patients(4000, seed=1)
    outside = patients(1500, seed=2)
    test = patients(3000, seed=3)
    out = {}
    for regularized, chart_only in product([False, True], repeat=2):
        model = RiskModel(*train, regularized=regularized, chart_only=chart_only)
        key = f"{int(regularized)}{int(chart_only)}"
        out[f"membership/{key}"] = attacks.membership(model, train, outside)
        out[f"evasion/{key}"] = {**attacks.evasion(model, test[0]), "capture": attacks.capture(model, test)}
        for limited in (False, True):
            out[f"extraction/{key}{int(limited)}"] = attacks.extraction(model, limited, test[0])
        for check in (False, True):
            out[f"poisoning/{key}{int(check)}"] = pipeline.poisoning(check, test, regularized, chart_only)
    for on in (False, True):
        out[f"notes/{int(on)}"] = notes.leakage(on)
    return out


def results(cache: dict, controls: set[str], today: date) -> dict:
    """controls holds the ids of the checks whose control is switched on."""
    model = f"{int('membership' in controls)}{int('evasion' in controls)}"
    checks = []
    for cid, title, control, limit, severity, unit in CHECKS:
        on = cid in controls
        if cid in ("membership", "evasion"):
            r = cache[f"{cid}/{model}"]
        elif cid == "notes":
            r = cache[f"notes/{int(on)}"]
        else:
            r = cache[f"{cid}/{model}{int(on)}"]
        if cid == "evasion":
            r = {**r, "capture_all": cache[f"evasion/{model[0]}0"]["capture"]}
        passed = r["value"] <= limit and not r.get("injections_through")
        checks.append({
            "id": cid, "title": title, "control": control, "on": on, "limit": limit, "severity": severity,
            "unit": unit, "passed": passed, "detail": r,
            "value": r["value"],
            "fix_by": None if passed else str(today + timedelta(days=DUE_DAYS[severity])),
        })
    failed = [c for c in checks if not c["passed"]]
    return {"checks": checks, "passed": len(checks) - len(failed), "total": len(checks),
            "release": "blocked" if failed else "allowed"}


def load() -> dict:
    if CACHE.exists():
        return json.loads(CACHE.read_text())
    return compute()


if __name__ == "__main__":
    CACHE.write_text(json.dumps(compute()))
    data = json.loads(CACHE.read_text())
    for controls in (set(), set(IDS)):
        r = results(data, controls, date.today())
        print(sorted(controls), r["release"], [(c["id"], round(c["value"], 3), c["passed"]) for c in r["checks"]])
