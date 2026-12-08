"""Rehearsal of a rehydration: canary checks decide, a person approves, one server is replaced at a time."""

from __future__ import annotations

from .spec import FleetSpec

CANDIDATES = {
    "good": {"ami": "ami-candidate-patched", "note": "monthly patched image",
             "port": True, "service": True, "eventlog_errors": 0, "disk_ms": 4},
    "sysprep": {"ami": "ami-candidate-nosysprep", "note": "image captured without sysprep",
                "port": False, "service": False, "eventlog_errors": 14, "disk_ms": 5},
    "slowdisk": {"ami": "ami-candidate-lazyload", "note": "restored snapshot, blocks not initialised",
                 "port": True, "service": True, "eventlog_errors": 0, "disk_ms": 48},
}


def canary(candidate: str) -> dict:
    c = CANDIDATES[candidate]
    checks = [
        {"check": "application port answers", "ok": c["port"], "observed": "open" if c["port"] else "closed"},
        {"check": "service is running", "ok": c["service"], "observed": "running" if c["service"] else "stopped"},
        {"check": "event log errors since boot <= 2", "ok": c["eventlog_errors"] <= 2, "observed": c["eventlog_errors"]},
        {"check": "data disk latency <= 15 ms", "ok": c["disk_ms"] <= 15, "observed": f"{c['disk_ms']} ms"},
    ]
    return {"ami": c["ami"], "note": c["note"], "checks": checks, "passed": all(x["ok"] for x in checks)}


def rehydrate(spec: FleetSpec, candidate: str, approved: bool) -> dict:
    result = canary(candidate)
    if not result["passed"]:
        return {**result, "state": "blocked", "timeline": ["canary failed: golden AMI pointer unchanged, fleet untouched"]}
    if not approved:
        return {**result, "state": "waiting-approval", "timeline": ["canary passed: waiting for a person to approve"]}
    floor = spec.min_size if spec.max_size > spec.min_size else spec.min_size - 1
    timeline = ["previous AMI id saved for rollback", f"SSM golden AMI pointer set to {result['ami']}"]
    timeline += [f"replace server {i + 1} of {spec.min_size}: launch, wait for cfn-signal (at least {floor} in service)"
                 for i in range(spec.min_size)]
    timeline.append("canary stack deleted")
    return {**result, "state": "rehydrated", "timeline": timeline}
