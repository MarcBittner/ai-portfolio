"""Phased rollout: representative pilot, acceptance gates, pause and recovery decisions."""

from __future__ import annotations

import hashlib

from .data import FLEET
from .diagnose import ACTION, REMEDIABLE, diagnose

GATES = {"enrollment": 0.95, "freshness": 0.90, "employee_impact": 0.02}
WAVE_SHARE = [None, 0.10, 0.35, 1.0]
NAMES = ["Wave 1: representative pilot", "Wave 2: 10%", "Wave 3: 35%", "Wave 4: everyone else"]


def cohort_key(d: dict) -> tuple:
    return (d["os"], d["mdm"], d["segment"])


def in_scope() -> list[dict]:
    return [d for d in FLEET if d["in_inventory"] and d["hr_status"] == "active"]


def waves() -> list[list[dict]]:
    """Pilot = one device per (os, authority, network segment) cohort, so every kind of device is represented.
    Later waves are a fixed pseudo-random split of the rest."""
    pool = sorted(in_scope(), key=lambda d: d["id"])
    seen, pilot = set(), []
    for d in pool:
        k = cohort_key(d)
        if k not in seen:
            seen.add(k)
            pilot.append(d)
    order = sorted((d for d in pool if d not in pilot), key=lambda d: hashlib.md5(d["id"].encode()).hexdigest())
    total = len(pool)
    out, i = [pilot], 0
    for share in WAVE_SHARE[1:]:
        n = len(order) - i if share == 1.0 else round(total * share)
        out.append(order[i:i + n])
        i += n
    return out


def effective_cause(d: dict, remediated: set[str]) -> str:
    """Cause after the fixes found in earlier waves have been applied. Devices not yet migrated are projected healthy."""
    c = diagnose(d)["cause"]
    if c == "pending_migration" or c in remediated:
        return "healthy"
    return c


def evaluate(n: int, remediated: set[str] | None = None) -> dict:
    remediated = remediated or set()
    ws = waves()
    if not 1 <= n <= len(ws):
        raise ValueError("wave out of range")
    devs = ws[n - 1]
    causes = [effective_cause(d, remediated) for d in devs]
    ok = sum(c == "healthy" for c in causes)
    enrolled = sum(c in ("healthy", "stale_query", "mdm_conflict") for c in causes)
    fresh = sum(c in ("healthy", "mdm_conflict") for c in causes)
    conflict = sum(c == "mdm_conflict" for c in causes)
    bad = {c for c in causes if c in REMEDIABLE}
    m = {"enrollment": enrolled / len(devs), "freshness": fresh / max(enrolled, 1),
         "employee_impact": conflict / len(devs)}
    gates = [
        {"gate": "enrollment", "value": round(m["enrollment"], 3), "need": f">= {GATES['enrollment']}", "pass": m["enrollment"] >= GATES["enrollment"]},
        {"gate": "freshness", "value": round(m["freshness"], 3), "need": f">= {GATES['freshness']}", "pass": m["freshness"] >= GATES["freshness"]},
        {"gate": "employee_impact", "value": round(m["employee_impact"], 3), "need": f"<= {GATES['employee_impact']}", "pass": m["employee_impact"] <= GATES["employee_impact"]},
    ]
    if n == 1:
        covered = len({cohort_key(d) for d in devs})
        total = len({cohort_key(d) for d in in_scope()})
        gates = [{"gate": "pilot coverage", "value": f"{covered}/{total} cohorts", "need": "all cohorts", "pass": covered == total}]
        verdict = "PROMOTE" if all(g["pass"] for g in gates) else "HOLD"
    else:
        verdict = "PROMOTE" if all(g["pass"] for g in gates) else "PAUSE"
    findings: dict[tuple, list[str]] = {}
    for d, c in zip(devs, causes, strict=True):
        if c in REMEDIABLE:
            findings.setdefault((d["os"], c), []).append(d["id"])
    recovery = [{"os": o, "cause": c, "n": len(v), "ids": v, "do": ACTION[c][0], "owner": ACTION[c][1],
                 "employee_impact": c == "mdm_conflict",
                 "pause_scope": "this cohort only" if c != "mdm_conflict" else "roll these devices back to the previous authority first"}
                for (o, c), v in sorted(findings.items())]
    return {"wave": n, "name": NAMES[n - 1], "size": len(devs), "verdict": verdict, "gates": gates, "recovery": recovery,
            "remediated": sorted(remediated), "healthy": ok,
            "cohorts": len({cohort_key(d) for d in devs}), "newly_found": sorted(bad)}


def known_fixes(n: int) -> set[str]:
    """Fixes learned in waves before n, assumed applied by the time wave n starts."""
    fixed: set[str] = set()
    for k in range(1, n):
        fixed |= set(evaluate(k, fixed)["newly_found"])
    return fixed


def run_all() -> list[dict]:
    out = []
    fixed: set[str] = set()
    for n in range(1, 5):
        res = evaluate(n, fixed)
        new = res["newly_found"]
        after = evaluate(n, fixed | set(new))["verdict"] if new else res["verdict"]
        out.append({"wave": n, "name": NAMES[n - 1], "size": res["size"], "verdict": res["verdict"], "new_findings": new,
                    "after_fixes": after, "fixes_known": sorted(fixed), "gates": res["gates"], "recovery": res["recovery"]})
        fixed |= set(new)
    return out
