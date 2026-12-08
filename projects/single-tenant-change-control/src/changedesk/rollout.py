"""Simulated apply with a health gate, and a hash-chained audit log."""
import hashlib
import json

STAGES = [("plan", 0.2), ("canary replica", 0.3), ("half of the tenant's nodes", 0.4), ("all nodes", 0.5)]
ERROR_BUDGET = 1.0


def simulate(inject_fault=False):
    steps = []
    for i, (stage, errors) in enumerate(STAGES):
        errors = 4.2 if inject_fault and i == 2 else errors
        ok = errors <= ERROR_BUDGET
        steps.append({"stage": stage, "error_rate_pct": errors, "gate": "pass" if ok else "fail"})
        if not ok:
            steps.append({"stage": "roll back to previous tenant model", "error_rate_pct": 0.3, "gate": "pass"})
            return "rolled back", steps
    return "applied", steps


def _digest(entry):
    return hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()


def record(log, actor, event, detail):
    entry = {"n": len(log) + 1, "actor": actor, "event": event, "detail": detail,
             "prev": log[-1]["hash"] if log else "0" * 64}
    log.append({**entry, "hash": _digest(entry)})


def verify(log):
    prev = "0" * 64
    for e in log:
        if e["prev"] != prev or e["hash"] != _digest({k: v for k, v in e.items() if k != "hash"}):
            return False
        prev = e["hash"]
    return True
