"""In-memory run store, hash-chained audit log, approvals and the impact figures computed from them."""
from __future__ import annotations

import hashlib
import json
import statistics
import threading
import time
import uuid
from collections import Counter

from .agent import approvals_needed
from .cases import BY_ID

_lock = threading.Lock()
RUNS: dict[str, dict] = {}
AUDIT: list[dict] = []
BLOCKED: Counter = Counter()
MAX_RUNS, MAX_AUDIT = 200, 500


def _digest(entry: dict) -> str:
    return hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()


def log(actor: str, action: str, subject: str, detail: str = "") -> None:
    with _lock:
        entry = {"seq": AUDIT[-1]["seq"] + 1 if AUDIT else 1, "at": time.strftime("%H:%M:%SZ", time.gmtime()),
                 "actor": actor, "action": action, "subject": subject, "detail": detail,
                 "prev": AUDIT[-1]["hash"] if AUDIT else "genesis"}
        entry["hash"] = _digest(entry)
        AUDIT.append(entry)
        del AUDIT[:-MAX_AUDIT]


def chain_ok(entries: list[dict]) -> bool:
    for i, e in enumerate(entries):
        if e["hash"] != _digest({k: v for k, v in e.items() if k != "hash"}):
            return False
        if i and e["prev"] != entries[i - 1]["hash"]:
            return False
    return True


def failed_checks(result: dict) -> list[str]:
    return [next(c["check"] for c in a["checks"] if not c["ok"])
            for s in result["steps"] for a in s.get("attempts", []) if not a["ok"] and a["checks"]]


def record(result: dict) -> str:
    run_id = uuid.uuid4().hex[:8]
    RUNS[run_id] = {**result, "approvers": []}
    while len(RUNS) > MAX_RUNS:
        RUNS.pop(next(iter(RUNS)))
    for check in failed_checks(result):
        BLOCKED[check] += 1
        log("gate", "rejected", f"run {run_id}", check)
    log("agent", result["status"], f"run {run_id}", BY_ID[result["case"]].function)
    return run_id


def approve(run_id: str, approver: str) -> dict:
    run = RUNS[run_id]
    name = " ".join(approver.split()).lower()
    refuse = None
    if run["status"] not in ("awaiting_approval", "partially_approved"):
        refuse = f"nothing to approve: run is {run['status']}"
    elif not name or name == "agent":
        refuse = "the agent cannot approve its own change"
    elif name in run["approvers"]:
        refuse = "this person already approved; a second, different person is required"
    if refuse:
        log(name or "unknown", "approval refused", f"run {run_id}", refuse)
        return {"ok": False, "reason": refuse, "status": run["status"], "approvers": run["approvers"]}
    run["approvers"].append(name)
    need = approvals_needed(BY_ID[run["case"]])
    run["status"] = "merged (simulated)" if len(run["approvers"]) >= need else "partially_approved"
    log(name, "approved", f"run {run_id}", f"{len(run['approvers'])} of {need}")
    return {"ok": True, "reason": "", "status": run["status"], "approvers": run["approvers"]}


def impact() -> dict:
    runs = list(RUNS.values())
    attempts = [a for r in runs for s in r["steps"] for a in s.get("attempts", [])]
    model = [a for a in attempts if not a["source"].startswith("offline")]
    verified = [r["seconds"] for r in runs if r["patch"]]
    return {
        "runs": len(runs),
        "defects_proven": sum(bool(r["test"]) for r in runs),
        "no_defect_found": sum(r["status"] == "no_defect" for r in runs),
        "model_proposals": len(model),
        "model_proposals_accepted": sum(a["ok"] for a in model),
        "approved_changes": sum(r["status"].startswith("merged") for r in runs),
        "median_seconds_to_verified_fix": round(statistics.median(verified), 1) if verified else None,
        "rejections_by_check": dict(BLOCKED),
    }
