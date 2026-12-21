"""Manual runbooks written as steps with a check, an action, a verification and an undo.

A dry run evaluates every check and prints what would change. An apply runs the steps in order and,
if a verification fails, undoes the completed steps in reverse. Nothing here talks to a real cloud.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import dataclass

from .fleet import CLASSES, MAX_CONN, VCPU, WRAP_WARN, Db


@dataclass
class Step:
    name: str
    check: Callable[[Db], str | None]
    act: Callable[[Db], str]
    verify: Callable[[Db], str | None]
    undo: Callable[[Db], str]
    manual: str


def _bigger(d: Db) -> str:
    return CLASSES[CLASSES.index(d.instance_class) + 1]


def _resize_steps() -> list[Step]:
    def snap_check(d: Db) -> str | None:
        return None if d.storage_used_gb / d.storage_gb < 0.97 else "volume too full to snapshot safely"

    def class_check(d: Db) -> str | None:
        return "already the largest class" if d.instance_class == CLASSES[-1] else None

    def az_check(d: Db) -> str | None:
        return None if d.multi_az else "single-AZ: the class change is an outage, not a failover. Enable Multi-AZ first."

    def snap_act(d: Db) -> str:
        return "manual snapshot taken"

    def class_act(d: Db) -> str:
        d.meta = {"old": d.instance_class}
        d.instance_class = _bigger(d)
        d.cpu_pct = max(10, d.cpu_pct * VCPU[d.meta["old"]] // VCPU[d.instance_class])
        return f"instance class {d.meta['old']} to {d.instance_class} (standby first, then failover)"

    def class_undo(d: Db) -> str:
        new = d.instance_class
        d.cpu_pct = min(99, d.cpu_pct * VCPU[new] // VCPU[d.meta["old"]])
        d.instance_class = d.meta["old"]
        return f"instance class back to {d.instance_class}"

    def class_verify(d: Db) -> str | None:
        return "post-change check failed: connection count above limit for class" if d.connections > MAX_CONN[d.instance_class] else None

    return [
        Step("Confirm Multi-AZ", az_check, lambda d: "Multi-AZ confirmed", lambda d: None, lambda d: "nothing to undo", "Open the console, read the Multi-AZ field, hope it is right."),
        Step("Snapshot before the change", snap_check, snap_act, lambda d: None, lambda d: "snapshot kept", "Click Take snapshot, wait, paste the ARN into the ticket."),
        Step("Change instance class", class_check, class_act, class_verify, class_undo, "Modify the instance, apply during the window, watch CPU."),
    ]


def _replica_steps() -> list[Step]:
    def lag_check(d: Db) -> str | None:
        return "replica lag already high: a new replica would copy the same lag" if d.replica_lag_s >= 30 else None

    def add(d: Db) -> str:
        d.replicas += 1
        d.cpu_pct = max(10, d.cpu_pct * 70 // 100)
        return f"read replica {d.replicas} created; reporting reads moved to it"

    def undo(d: Db) -> str:
        d.replicas -= 1
        d.cpu_pct = min(99, d.cpu_pct * 100 // 70)
        return "read replica removed, reads back on the primary"

    def verify(d: Db) -> str | None:
        return "replica did not catch up" if d.replica_lag_s >= 60 else None

    return [Step("Check replica lag", lag_check, lambda d: "lag acceptable", lambda d: None, lambda d: "nothing to undo", "Look at ReplicaLag in CloudWatch."), Step("Add read replica", lambda d: None, add, verify, undo, "Create replica, wait, edit app config.")]


def _storage_steps() -> list[Step]:
    def grow(d: Db) -> str:
        d.meta = {"old": d.storage_gb}
        d.storage_gb = d.storage_gb + max(100, d.storage_gb // 2)
        return f"storage {d.meta['old']} to {d.storage_gb} GB (online, cannot shrink)"

    return [
        Step("Check storage was not changed in the last 6 hours", lambda d: None, lambda d: "RDS cooldown clear", lambda d: None, lambda d: "nothing to undo", "Check the last modification time."),
        Step("Grow storage", lambda d: None, grow, lambda d: None, lambda d: "RDS cannot shrink a volume: logged for the next planned rebuild", "Modify instance, raise allocated storage."),
    ]


def _freeze_steps() -> list[Step]:
    def check(d: Db) -> str | None:
        return None if d.txid_age >= WRAP_WARN else "not close enough to wraparound to justify a freeze"

    def freeze(d: Db) -> str:
        d.meta = {"old": d.txid_age}
        d.txid_age = 180_000_000
        return "VACUUM (FREEZE) run table by table, oldest first"

    def undo(d: Db) -> str:
        return "a vacuum cannot be undone, and does not need to be"

    return [Step("Check wraparound distance", check, lambda d: "distance confirmed", lambda d: None, lambda d: "nothing to undo", "Run the age(datfrozenxid) query by hand."), Step("Freeze oldest tables", lambda d: None, freeze, lambda d: "age still high after freeze" if d.txid_age >= WRAP_WARN else None, undo, "Run VACUUM FREEZE per table and watch I/O.")]


RUNBOOKS = {
    "resize": ("Scale up the instance class", _resize_steps),
    "replica": ("Add a read replica", _replica_steps),
    "storage": ("Grow storage", _storage_steps),
    "freeze": ("Freeze before transaction-id wraparound", _freeze_steps),
}


def catalog() -> list[dict]:
    return [{"id": k, "title": t, "steps": [{"name": s.name, "manual": s.manual} for s in f()]} for k, (t, f) in RUNBOOKS.items()]


def run(runbook: str, db: Db, *, apply: bool, inject_failure: bool = False) -> tuple[dict, Db]:
    title, build = RUNBOOKS[runbook]
    work = copy.deepcopy(db)
    work.meta = {}
    log: list[dict] = []
    done: list[tuple[Step, Db]] = []
    outcome = "dry-run" if not apply else "applied"
    for s in build():
        problem = s.check(work)
        if problem:
            log.append({"step": s.name, "state": "refused", "text": problem})
            outcome = "refused"
            break
        if not apply:
            preview = copy.deepcopy(work)
            preview.meta = {}
            log.append({"step": s.name, "state": "would run", "text": s.act(preview)})
            work = preview
            continue
        before = copy.deepcopy(work)
        text = s.act(work)
        bad = s.verify(work)
        if inject_failure and s.name == build()[-1].name:
            bad = "injected fault: health check after the change failed"
        log.append({"step": s.name, "state": "failed" if bad else "done", "text": bad if bad else text})
        done.append((s, before))
        if bad:
            outcome = "rolled back"
            for step, snap in reversed(done):
                undo_text = step.undo(work)
                log.append({"step": step.name, "state": "undone", "text": undo_text})
                work.__dict__.update({k: v for k, v in snap.__dict__.items() if k != "meta"})
            break
    result = {"runbook": runbook, "title": title, "database": db.name, "outcome": outcome, "log": log}
    if outcome in ("dry-run", "refused", "rolled back"):
        return result, db
    work.meta = {}
    return result, work
