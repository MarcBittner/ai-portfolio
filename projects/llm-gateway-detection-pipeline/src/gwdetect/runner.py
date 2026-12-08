"""A scan walks the detections one tool call at a time so the kill switch can stop it between steps."""

import itertools
import threading
import time

from gwdetect import data, engine, guard, triage

_lock = threading.Lock()
RUNS: dict[str, dict] = {}
PENDING: dict[str, dict] = {}
AUDIT: list[dict] = []
EXECUTED: list[dict] = []
_ids = itertools.count(1)
STARTED = time.time()


def log(event: str, **kw) -> None:
    AUDIT.insert(0, {"t": time.strftime("%H:%M:%S"), "event": event, **kw})
    del AUDIT[200:]


def start(version: int) -> dict:
    with _lock:
        PENDING.clear()
        rid = f"run{next(_ids)}"
        plan = [r["id"] for r in engine.rules()]
        RUNS[rid] = {"id": rid, "version": version, "plan": plan, "next": 0, "total": len(plan), "auto_used": 0, "alerts": 0, "state": "running"}
        if len(RUNS) > 50:
            RUNS.pop(next(iter(RUNS)))
    log("scan started", run=rid, rules=len(plan), version=version)
    return RUNS[rid]


def _execute(act: dict, run: str) -> str:
    rec = {"id": f"x{len(EXECUTED) + 1}", "action": act["action"], "target": act["target"], "run": run, "by": "pipeline"}
    EXECUTED.append(rec)
    log("action executed", action=rec["action"], target=rec["target"], run=run)
    return rec["id"]


def step(rid: str) -> dict | None:
    r = RUNS.get(rid)
    if r is None:
        return None
    if guard.KILL.engaged:
        r["state"] = "killed"
        log("scan stopped by kill switch", run=rid, at=r["next"])
        return {"run": r, "stopped": True}
    if r["next"] >= r["total"]:
        r["state"] = "done"
        return {"run": r, "done": True}
    rule_id = r["plan"][r["next"]]
    alerts = engine.run(rule_id, data.day()["events"], r["version"])
    cases = []
    for a in alerts:
        c = triage.case(a)
        c["actions"] = triage.propose(engine.rule(rule_id), c["evidence"], r["auto_used"])
        for act in c["actions"]:
            if act.get("ok") and act.get("mode") == "auto":
                act["executed"] = _execute(act, rid)
                r["auto_used"] += 1
            elif act.get("ok"):
                pid = f"p{len(PENDING) + 1}"
                PENDING[pid] = {"id": pid, "alert": a["id"], **{k: act[k] for k in ("action", "target", "does")}, "state": "waiting"}
                act["pending"] = pid
                log("queued for approval", pid=pid, action=act["action"], target=act["target"])
        cases.append(c)
    r["alerts"] += len(alerts)
    r["next"] += 1
    if r["next"] >= r["total"]:
        r["state"] = "done"
    return {"run": r, "tool": {"name": "run_detection", "rule": rule_id, "version": r["version"]}, "cases": cases}


def decide(pid: str, approve: bool) -> tuple[dict | None, str]:
    p = PENDING.get(pid)
    if p is None:
        return None, "unknown approval"
    if p["state"] != "waiting":
        return None, f"already {p['state']}"
    if guard.KILL.engaged:
        return None, "kill switch is engaged"
    p["state"] = "approved" if approve else "rejected"
    if approve:
        EXECUTED.append({"id": f"x{len(EXECUTED) + 1}", "action": p["action"], "target": p["target"], "run": "", "by": "human"})
    log("human " + p["state"], pid=pid, action=p["action"], target=p["target"])
    return p, ""
