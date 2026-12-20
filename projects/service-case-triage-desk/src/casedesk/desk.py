from __future__ import annotations

import hashlib
import json
import time

from casedesk import ai, rules


class DeskError(Exception):
    def __init__(self, status: int, msg: str):
        super().__init__(msg)
        self.status, self.msg = status, msg


class Desk:
    def __init__(self):
        self.cases: dict[str, dict] = {}
        self.audit: list[dict] = []
        self.n = 0

    def _log(self, actor: str, action: str, case: str, detail: dict):
        prev = self.audit[-1]["hash"] if self.audit else "0" * 16
        e = {"t": time.strftime("%H:%M:%S"), "actor": actor, "action": action, "case": case, "detail": detail}
        e["hash"] = hashlib.sha256((prev + json.dumps(e, sort_keys=True)).encode()).hexdigest()[:16]
        self.audit.append(e)

    def create(self, data: dict, actor: str, use_model: bool = True, simulate: str = "") -> dict:
        errs = rules.validate(data)
        if errs:
            self._log(actor, "rejected", "-", {"errors": [e["message"][:3] for e in errs]})
            raise DeskError(400, json.dumps(errs))
        self.n += 1
        cid = f"00001{self.n:03d}"
        sug = ai.triage(data["subject"], data["description"], use_model, simulate)
        case = {"id": cid, "status": "New", "applied": False, "suggestion": sug, **{
            k: data.get(k) for k in ("subject", "description", "contact_email", "origin", "matter_number")},
            "priority": data.get("priority") or "Medium", "category": None}
        case["queue"], case["rule"] = rules.DEFAULT_QUEUE, "default: awaiting human review"
        case["preview_route"] = rules.route({"priority": sug["priority"], "category": sug["category"]})
        self.cases[cid] = case
        self._log(actor, "created", cid, {"queue": case["queue"], "suggested": sug["category"],
                                          "redactions": sug["redactions"], "model_error": bool(sug["error"])})
        return case

    def review(self, cid: str, action: str, category: str | None, priority: str | None, reviewer: str) -> dict:
        c = self.cases.get(cid)
        if not c:
            raise DeskError(404, "Case not found")
        if c["applied"]:
            raise DeskError(409, "Case already reviewed")
        sug = c["suggestion"]
        if action == "accept":
            category, priority = sug["category"], sug["priority"]
        elif action != "override":
            raise DeskError(400, "action must be accept or override")
        if category not in rules.CATEGORIES or priority not in rules.PRIORITIES:
            raise DeskError(400, "category or priority is not in the allowed picklist")
        if priority in ("High", "Urgent") and not (c.get("matter_number") or "").strip():
            raise DeskError(400, "VR5: High and Urgent cases need a matter number.")
        c.update(category=category, priority=priority, applied=True, status="Open")
        r = rules.route(c)
        c["queue"], c["rule"] = r["queue"], r["rule"]
        self._log(reviewer, action, cid, {"category": category, "priority": priority, "queue": c["queue"]})
        return c
