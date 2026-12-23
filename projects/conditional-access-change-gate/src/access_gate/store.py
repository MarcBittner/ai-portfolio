"""In-memory tenant state and a hash-chained evidence log. Shared by all visitors; Reset restores it."""

import copy
import hashlib
import json
import threading
from datetime import UTC, datetime, timedelta

from . import data
from . import policy as pol

STATES = {"report": "enabledForReportingButNotEnforced", "enforce": "enabled"}


class Refused(Exception):
    pass


def _hash(entry: dict) -> str:
    return hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()


class Store:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.log: list[dict] = []
            self.reported: dict[str, str] = {}
            self.enforced: dict[str, dict] = {}
            self.grants: list[dict] = []
            self.offset_hours = 0
            self.directory = {a["id"]: {"enabled": True, "groups": list(a["groups"]), "sessions": True}
                              for a in data.accounts()}
            self.directory["affil05"] = {"enabled": False, "groups": [], "sessions": False}
            self.hr = {e["id"]: {**copy.deepcopy(e), "status": "waiting", "calls": [], "alert": ""}
                       for e in data.HR_EVENTS}
            self.fail_once = {"hr-3"}

    def now(self) -> datetime:
        return datetime.now(UTC) + timedelta(hours=self.offset_hours)

    def record(self, actor: str, action: str, detail: dict) -> dict:
        entry = {"seq": len(self.log) + 1, "at": self.now().isoformat(timespec="seconds"), "actor": actor,
                 "action": action, "detail": detail, "prev": self.log[-1]["hash"] if self.log else "0" * 64}
        entry["hash"] = _hash(entry)
        self.log.append(entry)
        return entry

    def verify(self) -> dict:
        prev = "0" * 64
        for e in self.log:
            body = {k: v for k, v in e.items() if k != "hash"}
            if e["prev"] != prev or _hash(body) != e["hash"]:
                return {"ok": False, "entries": len(self.log), "broken_at": e["seq"]}
            prev = e["hash"]
        return {"ok": True, "entries": len(self.log), "broken_at": None}

    def rollout(self, change: str, ring: str, exclude: list[str], mode: str, author: str, approver: str) -> dict:
        with self.lock:
            p = pol.policy(change, ring, exclude)
            result = pol.what_if(p)
            d = result["digest"]
            if mode == "report":
                self.reported[d] = author
                self.record(author, "report-only", {"policy": p, "digest": d, "would_block": result["blocked"]})
            elif mode == "enforce":
                why = None
                if result["stops"]:
                    why = "The gate is BLOCKED: " + " ".join(result["stops"])
                elif d not in self.reported:
                    why = "Run this exact policy in report-only first."
                elif approver == self.reported[d]:
                    why = f"{approver} ran the report-only step. A second person has to approve enforcement."
                if why:
                    self.record(approver, "enforce refused", {"digest": d, "why": why})
                    raise Refused(why)
                self.enforced[change] = {"digest": d, "ring": p["ring"], "approved_by": approver}
                self.record(approver, "enforce", {"policy": p, "digest": d, "author": self.reported[d]})
            else:
                self.enforced.pop(change, None)
                self.record(approver, "roll back to report-only", {"policy": p, "digest": d})
            state = STATES["enforce" if mode == "enforce" else "report"]
            return {"state": state, "digest": d, "graph": pol.graph_request(p, state),
                    "terraform": pol.terraform(p, state)}

    def active_grants(self) -> list[dict]:
        now = self.now()
        return [g for g in self.grants if datetime.fromisoformat(g["expires"]) > now]

    def elevate(self, user: str, role: str, hours: int, reason: str, approver: str) -> dict:
        with self.lock:
            why = None
            if role not in data.ELIGIBLE.get(user, []):
                why = f"{user} is not eligible for {role}."
            elif approver == user:
                why = "You cannot approve your own elevation."
            elif approver not in data.ELIGIBLE:
                why = f"{approver} is not an approver."
            elif not 1 <= hours <= data.ROLES[role]:
                why = f"{role} is limited to {data.ROLES[role]} hours."
            elif len(reason.strip()) < 10:
                why = "Give a reason of at least 10 characters, such as a change ticket."
            if why:
                self.record(approver, "elevation refused", {"user": user, "role": role, "why": why})
                raise Refused(why)
            grant = {"user": user, "role": role, "approved_by": approver, "reason": reason.strip(),
                     "expires": (self.now() + timedelta(hours=hours)).isoformat(timespec="seconds")}
            self.grants.append(grant)
            self.record(approver, "elevation granted", dict(grant))
            return grant

    def advance(self, hours: int) -> None:
        with self.lock:
            before = self.active_grants()
            self.offset_hours += hours
            active = self.active_grants()
            for g in before:
                if g not in active:
                    self.record("system", "elevation expired", {"user": g["user"], "role": g["role"]})

    def _plan(self, event: dict) -> list[dict]:
        u = event["user"]
        root = "https://graph.microsoft.com/v1.0"

        def member(group: str, add: bool) -> dict:
            path = f"{root}/groups/<{group}>/members/" + ("$ref" if add else f"<{u}>/$ref")
            return {"method": "POST" if add else "DELETE", "url": path, "op": "add" if add else "remove",
                    "group": group}

        if event["type"] == "joiner":
            calls = [{"method": "PATCH", "url": f"{root}/users/{u}", "op": "enable"}]
            return calls + [member(g, True) for g in event["groups"]]
        if event["type"] == "mover":
            return [member(g, False) for g in event["remove"]] + [member(g, True) for g in event["add"]]
        calls = [{"method": "PATCH", "url": f"{root}/users/{u}", "op": "disable"},
                 {"method": "POST", "url": f"{root}/users/{u}/revokeSignInSessions", "op": "revoke"}]
        return calls + [member(g, False) for g in event["groups"]]

    def run_hr(self) -> list[dict]:
        """Unattended run. A failed call stops that person only, raises an alert, and is safe to repeat."""
        with self.lock:
            for event in self.hr.values():
                if event["status"] == "done":
                    continue
                account = self.directory[event["user"]]
                event["calls"], event["alert"] = [], ""
                for n, call in enumerate(self._plan(event)):
                    if event["id"] in self.fail_once and n == 2:
                        self.fail_once.discard(event["id"])
                        event["calls"].append({**call, "result": "503 failed"})
                        event["status"] = "failed"
                        event["alert"] = (f"{event['user']}: {call['method']} failed with 503. Sign-in is already "
                                          "disabled. Group removal is not finished.")
                        self.record("automation", "alert", {"event": event["id"], "message": event["alert"]})
                        break
                    op = call["op"]
                    if op == "enable":
                        account["enabled"] = True
                    elif op == "disable":
                        account["enabled"] = False
                    elif op == "revoke":
                        account["sessions"] = False
                    elif op == "add" and call["group"] not in account["groups"]:
                        account["groups"].append(call["group"])
                    elif op == "remove" and call["group"] in account["groups"]:
                        account["groups"].remove(call["group"])
                    event["calls"].append({**call, "result": "ok"})
                else:
                    event["status"] = "done"
                    self.record("automation", f"{event['type']} completed",
                                {"event": event["id"], "user": event["user"], **account})
            return self.hr_view()

    def hr_view(self) -> list[dict]:
        return [{**e, "account": self.directory[e["user"]]} for e in self.hr.values()]
