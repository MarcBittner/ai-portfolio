"""Ticket state and the rules for moving a ticket to closed."""
from __future__ import annotations

import time

from . import ai, clients
from .diagnose import diagnose
from .etl import pipeline


class Refused(Exception):
    pass


def _change(f: dict) -> str:
    return f"{f['field']} = {', '.join(f['value']) if isinstance(f['value'], list) else f['value']}"


class Desk:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.started = time.monotonic()
        self.clients = clients.build()
        self.state = {t["id"]: {"ticket": t, "finding": None, "tested": False, "applied": False, "update": None,
                                "update_current": False, "closed": False, "activity": []}
                      for t in clients.TICKETS}

    def _get(self, tid: str) -> tuple[dict, dict]:
        if tid not in self.state:
            raise KeyError(tid)
        s = self.state[tid]
        return s, self.clients[s["ticket"]["client"]]

    def minutes_left(self, t: dict) -> int:
        return t["sla_minutes"] - t["age_minutes"] - int((time.monotonic() - self.started) // 60)

    def queue(self) -> list[dict]:
        out = []
        for s in self.state.values():
            t = s["ticket"]
            c = self.clients[t["client"]]
            status = "Closed" if s["closed"] else "Fix applied" if s["applied"] else \
                "Diagnosed" if s["finding"] else "Open"
            out.append({"id": t["id"], "title": t["title"], "priority": t["priority"], "client": c["name"],
                        "platform": c["platform"], "minutes_left": self.minutes_left(t), "status": status})
        return sorted(out, key=lambda x: (x["status"] == "Closed", x["minutes_left"]))

    def view(self, tid: str) -> dict:
        s, c = self._get(tid)
        t = s["ticket"]
        run = pipeline(c, c["control"])
        row = next(q for q in self.queue() if q["id"] == tid)
        return {**row, "said": t["said"], "report": t["report"], "control": c["control"], "checks": run["checks"],
                "by_store": run["by_store"], "log": run["log"], "finding": s["finding"], "tested": s["tested"],
                "applied": s["applied"], "update": s["update"], "update_current": s["update_current"],
                "closed": s["closed"], "activity": s["activity"], "runbook": c.get("runbook", [])}

    def diagnose(self, tid: str) -> dict:
        s, c = self._get(tid)
        if s["applied"]:
            raise Refused("The fix is already applied.")
        s["finding"] = diagnose(c, c["control"])
        if not s["finding"]:
            raise Refused("No known cause found. Escalate to a senior engineer.")
        s["activity"].append(f"Diagnosed: {s['finding']['cause']}")
        return self.view(tid)

    def test_fix(self, tid: str) -> dict:
        s, c = self._get(tid)
        f = s["finding"]
        if not f:
            raise Refused("Diagnose the ticket first.")
        trial = pipeline(c, dict(c["control"], **{f["field"]: f["value"]}))
        s["tested"] = all(x["ok"] for x in trial["checks"])
        s["activity"].append("Test run on a copy: " + ("all checks pass" if s["tested"] else "checks still fail"))
        return {"checks": trial["checks"], "by_store": trial["by_store"], "passed": s["tested"]}

    def apply(self, tid: str) -> dict:
        s, c = self._get(tid)
        if not s["tested"] or s["applied"]:
            raise Refused("Only a change that passed its test run can be applied, once.")
        f = s["finding"]
        c["control"] = dict(c["control"], **{f["field"]: f["value"]})
        s["applied"] = True
        s["update_current"] = False
        s["activity"].append(f"Control table changed: {_change(f)}. Load re-run.")
        return self.view(tid)

    def draft_update(self, tid: str) -> dict:
        s, c = self._get(tid)
        if s["closed"]:
            raise Refused("The ticket is closed.")
        total = f"{sum(r['total'] for r in pipeline(c, c['control'])['by_store']):,.2f}"
        s["update"] = ai.client_update(s["ticket"], s["applied"], total)
        s["update_current"] = s["applied"]
        s["activity"].append("Client update drafted")
        return self.view(tid)

    def close(self, tid: str) -> dict:
        s, c = self._get(tid)
        if s["closed"]:
            raise Refused("The ticket is already closed.")
        if not s["applied"] or not all(x["ok"] for x in pipeline(c, c["control"])["checks"]):
            raise Refused("Cannot close: the data checks are not passing.")
        if not s["update_current"]:
            raise Refused("Cannot close: draft the client update that reports the fix.")
        f, t = s["finding"], s["ticket"]
        c.setdefault("runbook", []).append(
            {"ticket": tid, "symptom": t["title"], "cause": f["cause"], "change": _change(f),
             "prevent": f["why"]})
        s["closed"] = True
        s["activity"].append(f"Closed with {self.minutes_left(t)} minutes left on the SLA")
        return self.view(tid)
