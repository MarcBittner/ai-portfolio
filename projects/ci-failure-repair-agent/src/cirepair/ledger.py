"""In-memory run store, hash-chained evidence log, approvals and the figures computed from them."""
from __future__ import annotations

import hashlib
import json
import statistics
import threading
import time
import uuid
from collections import Counter

_lock = threading.RLock()
RUNS: dict[str, dict] = {}
LOG: list[dict] = []
MAX_RUNS, MAX_LOG = 200, 500


def _digest(entry: dict) -> str:
    return hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()


def log(actor: str, action: str, subject: str, detail: str = "") -> None:
    with _lock:
        entry = {"seq": LOG[-1]["seq"] + 1 if LOG else 1, "at": time.strftime("%H:%M:%SZ", time.gmtime()),
                 "actor": actor, "action": action, "subject": subject, "detail": detail,
                 "prev": LOG[-1]["hash"] if LOG else "genesis"}
        entry["hash"] = _digest(entry)
        LOG.append(entry)
        del LOG[:-MAX_LOG]


def chain_ok(entries: list[dict]) -> bool:
    for i, e in enumerate(entries):
        if e["hash"] != _digest({k: v for k, v in e.items() if k != "hash"}):
            return False
        if i and e["prev"] != entries[i - 1]["hash"]:
            return False
    return True


def record(result: dict) -> str:
    run_id = uuid.uuid4().hex[:8]
    with _lock:
        RUNS[run_id] = {**result, "approvers": []}
        while len(RUNS) > MAX_RUNS:
            RUNS.pop(next(iter(RUNS)))
        subject = f"{result['job']} run {run_id}"
        for e in result["evidence"]:
            log("agent", "evidence", subject, f"{e['id']} {e['what']}: sha256 {hashlib.sha256(e['result'].encode()).hexdigest()[:12]}")
        log("agent", "triage", subject, result["cause"])
        for a in result["attempts"]:
            failed = next((c["check"] for c in a["checks"] if not c["ok"]), "")
            log("gate", "accepted" if a["ok"] else "rejected", subject, failed or a["source"])
    return run_id


def approve(run_id: str, approver: str) -> dict:
    with _lock:
        run = RUNS[run_id]
        name = " ".join(approver.split()).lower()
        refuse = None
        if run["status"] not in ("awaiting_approval", "partially_approved"):
            refuse = f"nothing to approve: run is {run['status'].replace('_', ' ')}"
        elif not name or name == "agent":
            refuse = "the agent cannot approve its own change"
        elif name in run["approvers"]:
            refuse = "this person already approved; a second, different person is required"
        if refuse:
            log(name or "unknown", "approval refused", f"run {run_id}", refuse)
        else:
            run["approvers"].append(name)
            done = len(run["approvers"]) >= run["approvals_needed"]
            run["status"] = "merged (simulated)" if done else "partially_approved"
            log(name, "approved", f"run {run_id}", f"{len(run['approvers'])} of {run['approvals_needed']}")
        return {"ok": not refuse, "reason": refuse or "", "status": run["status"], "approvers": run["approvers"]}


def health() -> dict:
    runs = list(RUNS.values())
    causes = Counter(r["cause"] for r in runs)
    return {
        "jobs_triaged": len(runs),
        "by_cause": dict(causes),
        "repairs_verified": sum(bool(r["patch"]) for r in runs),
        "repairs_merged": sum(r["status"].startswith("merged") for r in runs),
        "proposals_rejected_by_gate": sum(not a["ok"] for r in runs for a in r["attempts"]),
        "median_seconds_to_signal": round(statistics.median(r["seconds"] for r in runs), 2) if runs else None,
    }
