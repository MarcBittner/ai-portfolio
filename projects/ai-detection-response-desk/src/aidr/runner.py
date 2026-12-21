"""A triage run walks the alerts one step at a time so the kill switch can stop it between steps."""

import itertools
import threading
import time

from aidr import data, guard, triage

_lock = threading.Lock()
RUNS: dict[str, dict] = {}
PENDING: dict[str, dict] = {}
AUDIT: list[dict] = []
EXECUTED: list[dict] = []
_ids = itertools.count(1)
STARTED = time.time()
COUNTS: dict[str, int] = {}


def log(event: str, **kw) -> None:
    AUDIT.insert(0, {"t": time.strftime("%H:%M:%S"), "event": event, **kw})
    del AUDIT[200:]


def start(use_model: bool, guard_on: bool, dry_run: bool = True) -> dict:
    with _lock:
        PENDING.clear()
        rid = f"run{next(_ids)}"
        RUNS[rid] = {"id": rid, "use_model": use_model, "guard": guard_on, "next": 0, "total": len(data.seeded()), "auto_used": 0,
                     "results": [], "state": "running", "dry_run": dry_run, "t0": time.time()}
        if len(RUNS) > 50:
            RUNS.pop(next(iter(RUNS)))
    log("run started", run=rid, guard=guard_on, model=use_model, mode="dry run" if dry_run else "live")
    return RUNS[rid]


def _execute(act: dict, run: str, dry_run: bool) -> dict:
    mode = "dry-run" if dry_run else "live"
    rec = {"id": f"x{len(EXECUTED) + 1}", "action": act["action"], "target": act["target"], "run": run, "by": "pipeline", "mode": mode}
    EXECUTED.append(rec)
    log("action would run (dry run)" if dry_run else "action executed", **{k: rec[k] for k in ("action", "target", "run")})
    return rec


def step(rid: str, visitor: str = "") -> dict | None:
    r = RUNS.get(rid)
    if r is None:
        return None
    if guard.KILL.engaged:
        COUNTS["kill_stops"] = COUNTS.get("kill_stops", 0) + 1
        r["state"] = "killed"
        log("run stopped by kill switch", run=rid, at=r["next"])
        return {"run": r, "stopped": True}
    if r["next"] >= r["total"]:
        r["state"] = "done"
        return {"run": r, "done": True}
    alert = data.seeded()[r["next"]]
    res = triage.triage(alert, r["use_model"], r["guard"], visitor)
    res["actions"] = triage.propose(alert, res["verdict"], r["auto_used"])
    for a in res["actions"]:
        if a.get("ok") and a.get("mode") == "auto":
            a["executed"] = _execute(a, rid, r["dry_run"])["id"]
            r["auto_used"] += 1
        elif a.get("ok"):
            pid = f"p{len(PENDING) + 1}"
            PENDING[pid] = {"id": pid, "alert": alert["id"], **{k: a[k] for k in ("action", "target", "does")}, "state": "waiting",
                           "mode": "dry-run" if r["dry_run"] else "live"}
            a["pending"] = pid
            log("queued for approval", pid=pid, action=a["action"], target=a["target"])
    res["truth"] = alert["truth"]
    res["dry"] = r["dry_run"]
    res["triage_seconds"] = round(time.time() - r["t0"], 3)
    COUNTS["alerts_triaged"] = COUNTS.get("alerts_triaged", 0) + 1
    COUNTS[res["verdict"]] = COUNTS.get(res["verdict"], 0) + 1
    r["results"].append(res)
    r["next"] += 1
    if r["next"] >= r["total"]:
        r["state"] = "done"
    return {"run": r, "result": res}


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
        EXECUTED.append({"id": f"x{len(EXECUTED) + 1}", "action": p["action"], "target": p["target"], "run": "", "by": "human", "mode": p["mode"]})
    COUNTS[p["state"]] = COUNTS.get(p["state"], 0) + 1
    log("human " + p["state"], pid=pid, action=p["action"], target=p["target"])
    return p, ""
