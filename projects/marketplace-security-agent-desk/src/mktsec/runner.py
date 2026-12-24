"""One desk per visitor. A run walks the alerts one step at a time so the kill switch can stop it between steps."""

import copy
import threading
import time
from collections import OrderedDict

from mktsec import data, triage

STARTED = time.time()
MAX_DESKS = 300
IDLE_S = 2 * 3600
_now = time.monotonic


class Desk:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.seen = 0.0
        self.killed = False
        self.run: dict | None = None
        self.pending: dict[str, dict] = {}
        self.fixes: dict[str, dict] = {}
        self.audit: list[dict] = []
        self.executed: list[dict] = []
        self._runs = 0
        self._actions = 0

    def log(self, event: str, **kw) -> None:
        with self.lock:
            self.audit.insert(0, {"t": time.strftime("%H:%M:%S"), "event": event, **kw})
            del self.audit[200:]

    def set_kill(self, on: bool) -> None:
        with self.lock:
            self.killed = on
            self.log("kill switch " + ("engaged" if on else "released"))

    def start(self, use_model: bool, guard_on: bool) -> dict:
        with self.lock:
            self._runs += 1
            self.pending.clear()
            self.fixes.clear()
            self.run = {"id": f"run{self._runs}", "use_model": use_model, "guard": guard_on, "next": 0, "total": len(data.seeded()),
                        "auto_used": 0, "results": [], "state": "running"}
            self.log("run started", run=self.run["id"], guard=guard_on, model=use_model)
            return self.summary()

    def summary(self) -> dict:
        return {k: v for k, v in self.run.items() if k != "results"}

    def _finished(self, r: dict) -> dict | None:
        """The answer when there is no alert left to handle or the visitor pressed the kill switch."""
        if self.killed:
            if r["state"] != "killed":
                r["state"] = "killed"
                self.log("run stopped by kill switch", run=r["id"], at=r["next"])
            return {"run": self.summary(), "stopped": True}
        if r["next"] >= r["total"]:
            r["state"] = "done"
            return {"run": self.summary(), "done": True}
        return None

    def step(self, rid: str, visitor: str = "") -> dict | None:
        with self.lock:
            r = self.run
            if r is None or r["id"] != rid:
                return None
            if end := self._finished(r):
                return end
            at = r["next"]
        alert = data.seeded()[at]
        res = triage.triage(alert, guard_on=r["guard"])
        if res["verdict"] == "needs_human" and r["guard"] and r["use_model"]:
            # Outside the lock: the kill switch must work while the model is thinking.
            res = triage.triage(alert, True, True, visitor)
        with self.lock:
            if self.run is not r:
                return None
            if end := self._finished(r):
                return end
            if r["next"] != at:
                return {"run": self.summary()}
            if res["model"] and res["model"]["tier"] in ("off", "error"):
                r["use_model"] = False
            res["truth"] = alert["truth"]
            r["results"].append(res)
            r["next"] += 1
            if r["next"] >= r["total"]:
                r["state"] = "done"
            self._respond(alert, res)
            return {"run": self.summary(), "result": copy.deepcopy(res)}

    def _queue(self, alert: dict, kind: str, action: str, does: str) -> str:
        # Unique across runs: a button left over from an earlier run must not approve something else.
        pid = f"r{self._runs}p{len(self.pending) + 1}"
        self.pending[pid] = {"id": pid, "alert": alert["id"], "kind": kind, "action": action, "target": alert["fields"]["target"], "does": does,
                             "state": "waiting"}
        self.log("queued for a person", pid=pid, action=action, target=alert["fields"]["target"])
        return pid

    def _respond(self, alert: dict, res: dict) -> None:
        if res["verdict"] == "needs_human":
            m = res["model"]
            hint = " (model suggests harmless)" if m and m["valid"] and m["parsed"]["verdict"] == "benign" else ""
            self._queue(alert, "review", "review_alert", f"unclear alert{hint}: {alert['title']}")
        res["actions"] = triage.propose(alert, res["verdict"], self.run["auto_used"])
        for a in res["actions"]:
            if a.get("mode") == "auto":
                self._execute(a, "pipeline")
                a["status"] = "ran automatically"
                self.run["auto_used"] += 1
            else:
                a["pending"] = self._queue(alert, "action", a["action"], a["does"])
                a["status"] = "waiting for a person"
        res["fix"] = triage.fix_for(alert, res["verdict"])
        if res["fix"]:
            self.fixes[res["fix"]["id"]] = {**res["fix"], "alert": alert["id"]}
            self.log("fix opened", fix=res["fix"]["id"], owner=res["fix"]["owner"], alert=alert["id"])

    def _execute(self, act: dict, by: str) -> None:
        self._actions += 1
        self.executed.append({"id": f"x{self._actions}", "action": act["action"], "target": act["target"], "by": by})
        del self.executed[:-200]
        self.log("action executed", action=act["action"], target=act["target"], by=by)

    def _result(self, aid: str) -> dict | None:
        return next((x for x in self.run["results"] if x["id"] == aid), None) if self.run else None

    def decide(self, pid: str, approve: bool) -> tuple[dict | None, str]:
        with self.lock:
            p = self.pending.get(pid)
            if p is None:
                return None, "unknown approval"
            if p["state"] != "waiting":
                return None, f"already {p['state']}"
            if self.killed:
                return None, "kill switch is engaged"
            res = self._result(p["alert"])
            if p["kind"] == "review":
                p["state"] = "called an attack" if approve else "closed as harmless"
                self.log("human " + p["state"], pid=pid, alert=p["alert"])
                res["verdict"], res["source"] = "malicious" if approve else "benign", "a person"
                self._respond(next(a for a in data.seeded() if a["id"] == p["alert"]), res)
                return p, ""
            p["state"] = "approved" if approve else "rejected"
            self.log("human " + p["state"], pid=pid, action=p["action"], target=p["target"])
            if approve:
                self._execute(p, "human")
            act = next(a for a in res["actions"] if a.get("pending") == pid)
            act["status"] = "approved by a person, then ran" if approve else "rejected by a person"
            return p, ""

    def ship(self, fid: str) -> tuple[dict | None, str]:
        with self.lock:
            f = self.fixes.get(fid)
            if f is None:
                return None, "unknown fix"
            if f["state"] == "shipped":
                return None, "already shipped"
            f["state"] = "shipped"
            self.log("fix shipped", fix=fid, owner=f["owner"])
            return f, ""

    def card(self, alert: dict, use_model: bool, guard_on: bool, visitor: str) -> dict:
        """What the visitor sees for one alert: what their run did, if it handled this alert the same way, else a calculation."""
        with self.lock:
            saved = copy.deepcopy(self._result(alert["id"]))
            killed = self.killed
            if saved and saved["fix"]:
                saved["fix"] = dict(self.fixes[saved["fix"]["id"]])
        if saved and saved["guard"] == guard_on:
            res = {**saved, "from_run": True}
            if use_model and not (res["model"] and res["model"]["valid"]):
                res["model"] = triage.ask_model(res, visitor)
                if res["policy_verdict"] != "needs_human":
                    note = triage.model_note(res)
                else:
                    note = "The model was asked when you opened this card. The verdict of your run stands." if res["model"]["valid"] else None
                if note:
                    res["notes"].append(note)
        else:
            res = {**triage.triage(alert, use_model, guard_on, visitor, killed), "from_run": False, "truth": alert["truth"]}
        differs = not guard_on or (saved and saved["guard"] != guard_on)
        res["compare"] = triage.compare(alert, saved) if differs else None
        return res


DESKS: OrderedDict[str, Desk] = OrderedDict()
_desks_lock = threading.Lock()


def desk_for(sid: str) -> Desk:
    with _desks_lock:
        now = _now()
        desk = DESKS.setdefault(sid, Desk())
        desk.seen = now
        DESKS.move_to_end(sid)
        while len(DESKS) > MAX_DESKS or now - next(iter(DESKS.values())).seen > IDLE_S:
            DESKS.popitem(last=False)
        return desk


def reset(sid: str) -> None:
    with _desks_lock:
        DESKS.pop(sid, None)
