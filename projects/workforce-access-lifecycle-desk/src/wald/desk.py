"""Request handling: route a ticket to a plan, keep the approval gate and the audit trail."""
from __future__ import annotations

import re
from datetime import date, timedelta

from . import data, intake, lifecycle

ISSUE_FAMILIES = {"sso-device-trust": r"sign in|sso|device not trusted|log in",
                  "calendar-sync-slow": r"calendar|invite"}


def _user(uid):
    return next((u for u in data.USERS if u["id"] == uid), None)


def _by_name(name):
    return next((u for u in data.USERS if u["name"] == name.lower()), None)


def resolve_date(text: str) -> str:
    today = date.fromisoformat(data.TODAY)
    m = re.search(r"\d{4}-\d\d-\d\d", text)
    if m:
        return m.group(0)
    if "monday" in text.lower():
        return (today + timedelta(days=(7 - today.weekday()) % 7 or 7)).isoformat()
    return (today + timedelta(days=14)).isoformat()


def approver_pool(group: str, subject: dict | None) -> set[str]:
    if group == "manager":
        mgr = _user(subject["manager"]) if subject and subject.get("manager") else None
        return {mgr["name"]} if mgr else set()
    if group == "people_ops":
        return {"iris"}
    return {u["name"] for u in data.USERS if u["role"] == group and u["status"] == "active"}


class Desk:
    def __init__(self):
        self.requests: list[dict] = []
        self.audit: list[dict] = []

    def _log(self, rid: str, what: str):
        self.audit.append({"seq": len(self.audit) + 1, "request": rid, "event": what})

    def handle(self, text: str, requester: str = "dana") -> dict:
        clean, stripped = intake.scrub(text)
        kind = intake.classify(clean)
        f = intake.extract(clean)
        rid = f"R{len(self.requests) + 1}"
        r: dict = {"id": rid, "text": clean, "requester": requester.lower(), "kind": kind,
                   "fields": f, "injection_stripped": stripped, "plan": None, "decision": None,
                   "approvals": [], "state": "open", "note": ""}
        subject = _user(f.get("user")) if f.get("user") else None
        try:
            if kind == "onboarding":
                roles = f.get("roles") or []
                if not (f.get("new_name") and roles and f.get("country")):
                    r["note"] = "need a name, a role and a country to plan an onboarding"
                else:
                    r["plan"] = lifecycle.plan_join(f["new_name"], roles[0], f["country"], resolve_date(clean))
            elif kind == "offboarding":
                if not subject:
                    r["note"] = "name the person who is leaving"
                else:
                    r["plan"] = lifecycle.plan_leave(subject, involuntary=bool(f.get("urgent")))
            elif kind == "role_change":
                roles = [x for x in f.get("roles") or [] if not subject or x != subject["role"]]
                if not (subject and roles):
                    r["note"] = "need a person and the new role"
                else:
                    r["plan"] = lifecycle.plan_move(subject, roles[0])
            elif kind == "access_request":
                if not subject or not f.get("group"):
                    r["note"] = "need who is asking and what they want access to"
                else:
                    app = (f.get("apps") or [None])[0] or ("okta" if "okta" in f["group"] else "aws")
                    r["decision"] = {"app": app, "group": f["group"], **lifecycle.check_access(subject, app, f["group"])}
                    if r["decision"]["decision"] == "approve":
                        r["approvals"] = [{"by": r["decision"]["approver"], "reason": r["decision"]["reason"]}]
            elif kind == "device_issue" and f.get("device_lost") and subject:
                r["plan"] = {"kind": "device", "subject": subject["name"], "warnings": [], "approvals": [],
                             "steps": [lifecycle._step(1, "mdm", "lock now and queue a wipe", lifecycle.API["mdm"]["wipe"]),
                                       lifecycle._step(2, "okta", "end sessions and reset factors", lifecycle.API["okta"]["sessions"]),
                                       lifecycle._step(3, "mdm", "ship a replacement", "procurement ticket")]}
            elif kind == "incident":
                r["incident"] = next((k for k, p in ISSUE_FAMILIES.items() if re.search(p, clean.lower())),
                                     "sso-device-trust")
            elif kind == "device_issue":
                r["note"] = "hardware support: troubleshoot, then swap if not fixed"
            else:
                r["note"] = "not clear what is being asked: reply with a question"
        except ValueError as e:
            r["note"] = str(e)
        if r["plan"]:
            r["approvals"] = list(r["plan"]["approvals"])
            r["subject_user"] = subject["name"] if subject else None
        for a in r["approvals"]:
            a["state"] = "pending"
        r["state"] = "waiting for approval" if r["approvals"] else ("ready" if (r["plan"] or r["decision"]) else "needs info")
        if r.get("incident"):
            r["state"] = "ready"
        if r["decision"] and r["decision"]["decision"] == "deny":
            r["state"] = "denied"
        if r["decision"] and r["decision"]["decision"] == "allow":
            r["state"] = "ready"
        self.requests.append(r)
        self._log(rid, f"{kind} opened by {r['requester']}" + (" (instruction-like text removed)" if stripped else ""))
        return r

    def decide(self, rid: str, approver: str, choice: str = "approve") -> dict:
        r = next((x for x in self.requests if x["id"] == rid), None)
        if not r:
            return {"ok": False, "status": 404, "error": "unknown request"}
        who = _by_name(approver)
        if not who or who["status"] != "active":
            return {"ok": False, "status": 403, "error": f"{approver} is not an active employee"}
        pending = [a for a in r["approvals"] if a["state"] == "pending"]
        if not pending:
            return {"ok": False, "status": 409, "error": "nothing is waiting for approval"}
        subj = _by_name(r["subject_user"]) if r.get("subject_user") else _user((r["fields"] or {}).get("user"))
        if who["name"] in (r["requester"], subj["name"] if subj else None):
            self._log(rid, f"refused: {who['name']} is the requester or the subject")
            return {"ok": False, "status": 403, "error": "the requester or the person affected cannot approve"}
        mine = next((a for a in pending if who["name"] in approver_pool(a["by"], subj)), None)
        if not mine:
            self._log(rid, f"refused: {who['name']} is not in {', '.join(a['by'] for a in pending)}")
            return {"ok": False, "status": 403,
                    "error": f"{who['name']} is not an approver for: {', '.join(a['by'] for a in pending)}"}
        mine["state"] = "approved" if choice == "approve" else "declined"
        mine["by_person"] = who["name"]
        self._log(rid, f"{who['name']} {mine['state']} for {mine['by']}")
        if any(a["state"] == "declined" for a in r["approvals"]):
            r["state"] = "declined"
        elif all(a["state"] == "approved" for a in r["approvals"]):
            r["state"] = "approved: dry run only, nothing was sent"
        return {"ok": True, "request": r}

    def summary(self) -> list[dict]:
        return [{"id": r["id"], "kind": r["kind"], "state": r["state"], "text": r["text"][:60]} for r in self.requests]
