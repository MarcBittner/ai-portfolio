"""A triage run walks the alerts one step at a time so the kill switch can stop it between steps."""

import itertools
import threading
import time

from mktsec import data, guard, triage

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


def start(use_model: bool, guard_on: bool) -> dict:
    with _lock:
        PENDING.clear()
        rid = f"run{next(_ids)}"
        RUNS[rid] = {"id": rid, "use_model": use_model, "guard": guard_on, "next": 0, "total": len(data.seeded()), "auto_used": 0,
                     "results": [], "state": "running"}
        if len(RUNS) > 50:
            RUNS.pop(next(iter(RUNS)))
    log("run started", run=rid, guard=guard_on, model=use_model)
    return RUNS[rid]


def _execute(act: dict, run: str) -> dict:
    rec = {"id": f"x{len(EXECUTED) + 1}", "action": act["action"], "target": act["target"], "run": run, "by": "pipeline"}
    EXECUTED.append(rec)
    log("action executed", **{k: rec[k] for k in ("action", "target", "run")})
    return rec


def step(rid: str, visitor: str = "") -> dict | None:
    r = RUNS.get(rid)
    if r is None:
        return None
    if guard.KILL.engaged:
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
            a["executed"] = _execute(a, rid)["id"]
            r["auto_used"] += 1
        elif a.get("ok"):
            pid = f"p{len(PENDING) + 1}"
            PENDING[pid] = {"id": pid, "alert": alert["id"], **{k: a[k] for k in ("action", "target", "does")}, "state": "waiting"}
            a["pending"] = pid
            log("queued for approval", pid=pid, action=a["action"], target=a["target"])
    res["truth"] = alert["truth"]
    if res["fix"]:
        log("fix opened", fix=res["fix"]["id"], owner=res["fix"]["owner"], alert=alert["id"])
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
        EXECUTED.append({"id": f"x{len(EXECUTED) + 1}", "action": p["action"], "target": p["target"], "run": "", "by": "human"})
    log("human " + p["state"], pid=pid, action=p["action"], target=p["target"])
    return p, ""
