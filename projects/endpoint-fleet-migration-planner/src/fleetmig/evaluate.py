"""Offline eval: no model call. Diagnosis per class, linter on labelled queries, rollout decisions."""

from __future__ import annotations

import copy

from . import osq, rollout
from .data import FLEET
from .diagnose import CAUSES, diagnose

BASE = {"id": "X", "host": "x", "os": "macos", "os_version": "14.5", "team": "sales", "segment": "hq", "mdm": "jamf",
        "in_inventory": True, "hr_status": "active", "agent_installed": True, "fleet_enrolled": True, "agent_version": "1.31.0",
        "last_seen_h": 0, "results_age_h": 0, "flaps": 0, "encrypted": True, "pkg_built": "2026-05-02", "log": ["orbit: ok"]}


def case(label: str, **kw) -> tuple[dict, str]:
    d = copy.deepcopy(BASE)
    d.update(kw)
    return d, label


HARD = [
    case("healthy", hr_status="leave", last_seen_h=3),
    case("healthy", flaps=3, log=["policy flipped 3 times"]),
    case("ghost_record", in_inventory=False, fleet_enrolled=False, log=["orbit: 401 invalid enroll secret"]),
    case("agent_stopped", last_seen_h=200, hr_status="active", log=["orbit.service: Failed"]),
    case("expected_offline", hr_status="leave", last_seen_h=300, log=["x", "leave"]),
    case("stale_query", results_age_h=60, last_seen_h=0, log=["query exceeded watchdog"]),
    case("mdm_conflict", flaps=9, log=["policy flipped 9 times"]),
    case("pending_migration", agent_installed=False, fleet_enrolled=False, log=["incumbent only"]),
    case("tls_inspection", fleet_enrolled=False, last_seen_h=None, results_age_h=None, log=["x509: unknown authority"]),
    case("healthy", results_age_h=3, last_seen_h=1),
    case("healthy", last_seen_h=70),
    case("enroll_secret_rejected", fleet_enrolled=False, last_seen_h=None, results_age_h=None, log=["401 invalid enroll secret"]),
]

LINT = [
    ("SELECT 1 FROM disk_encryption WHERE encrypted = 1;", ["macos", "linux"], 3600, True),
    ("SELECT 1 FROM disk_encryption WHERE encrypted = 1;", ["windows", "macos"], 3600, False),
    ("SELECT 1 FROM bitlocker_info WHERE protection_status = 1;", ["windows"], 3600, True),
    ("SELECT * FROM file;", ["linux"], 14400, False),
    ("SELECT 1 FROM file WHERE path = '/etc/hosts';", ["linux"], 14400, True),
    ("SELECT 1 FROM file WHERE path = '/etc/hosts';", ["linux"], 600, False),
    ("DELETE FROM processes;", ["linux"], 3600, False),
    ("SELECT 1 FROM os_version; DROP TABLE x;", ["linux"], 3600, False),
    ("SELECT 1 FROM secret_store;", ["linux"], 3600, False),
    ("SELECT 1 FROM os_version WHERE version >= '14.0';", ["macos"], 60, False),
    ("SELECT 1 FROM os_version WHERE version >= '14.0';", ["macos"], 3600, True),
    ("SELECT 1 FROM processes WHERE name = 'orbit';", ["linux"], 3600, True),
    ("SELECT 1 FROM processes WHERE name = 'orbit';", ["linux"], 300, False),
    ("PRAGMA table_info(x);", ["linux"], 3600, False),
    ("SELECT 1 FROM os_version WHERE name = 'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA';", ["linux"], 3600, False),
    ("SELECT 1 FROM os_version", ["fedora"], 3600, False),
]


def diagnosis() -> dict:
    per: dict[str, dict] = {c: {"n": 0, "right": 0} for c in CAUSES}
    rows = [(d, d["truth"]) for d in FLEET] + HARD
    for d, truth in rows:
        got = diagnose(d)["cause"]
        per[truth]["n"] += 1
        per[truth]["right"] += got == truth
    n = sum(v["n"] for v in per.values())
    right = sum(v["right"] for v in per.values())
    hard_right = sum(diagnose(d)["cause"] == t for d, t in HARD)
    return {"per_class": per, "n": n, "accuracy": round(right / n, 3), "hard_cases": len(HARD), "hard_right": hard_right}


def linting() -> dict:
    right = sum(osq.lint({"query": q, "platforms": p, "interval": i, "resolution": "Ask IT."})["ok"] == ok for q, p, i, ok in LINT)
    return {"n": len(LINT), "right": right, "accuracy": round(right / len(LINT), 3)}


def rollouts() -> dict:
    steps = rollout.run_all()
    ok = steps[0]["verdict"] == "PROMOTE" and all(s["after_fixes"] == "PROMOTE" for s in steps) and any(s["verdict"] == "PAUSE" for s in steps[1:])
    return {"steps": [{k: s[k] for k in ("wave", "verdict", "new_findings", "after_fixes")} for s in steps], "as_designed": ok}


def report() -> dict:
    d, lt, ro = diagnosis(), linting(), rollouts()
    return {"diagnosis": d, "lint": lt, "rollout": ro,
            "gate": {"diagnosis >= 0.97": d["accuracy"] >= 0.97, "lint == 1.0": lt["accuracy"] == 1.0, "rollout as designed": ro["as_designed"]}}


if __name__ == "__main__":
    import sys

    r = report()
    d = r["diagnosis"]
    print(f"diagnosis: {d['accuracy']} over {d['n']} devices ({d['hard_right']}/{d['hard_cases']} hand-written edge cases)")
    for c, v in d["per_class"].items():
        print(f"  {c:24} {v['right']}/{v['n']}")
    print(f"lint: {r['lint']['right']}/{r['lint']['n']}")
    for s in r["rollout"]["steps"]:
        print(f"wave {s['wave']}: {s['verdict']} new={s['new_findings']} after fixes {s['after_fixes']}")
    for k, v in r["gate"].items():
        print(("PASS " if v else "FAIL ") + k)
    sys.exit(0 if all(r["gate"].values()) else 1)
