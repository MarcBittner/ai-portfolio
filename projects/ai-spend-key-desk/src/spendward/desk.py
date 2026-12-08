"""State for one visitor session: keys, accounts, approvals, audit log, and the gateway check."""
from __future__ import annotations

import copy
from datetime import timedelta
from math import fsum

from . import agent, brief, data, offboard, spend


class Desk:
    def __init__(self):
        self.reset()

    def reset(self):
        self.keys = data.keys()
        self.usage = data.usage()
        self.accounts = copy.deepcopy(data.ACCOUNTS)
        self.direct = copy.deepcopy(data.DIRECT_KEYS)
        self.offboarded = dict(data.OFFBOARDED)
        self.requests: dict[int, dict] = {}
        self.log: list[str] = []

    def note(self, line: str):
        self.log.append(line)
        del self.log[:-100]

    def overview(self) -> dict:
        found = spend.findings(self.keys, self.usage, self.offboarded)
        grouped = spend.by_key(self.usage)
        daily = spend.daily_totals(self.usage)
        rows = []
        for k in self.keys.values():
            rows.append({**k, "spent_30d": round(spend.month_total(grouped.get(k["id"], [])))})
        devices = [f"{d['device']} ({d['owner']}): " + ", ".join(
            x for x, bad in (("not encrypted", not d["encrypted"]), (f"unpatched {d['patched_days']} days", d["patched_days"] > data.PATCH_MAX_DAYS), ("no endpoint protection", not d["edr"])) if bad)
            for d in data.DEVICES if not d["encrypted"] or not d["edr"] or d["patched_days"] > data.PATCH_MAX_DAYS]
        renew = spend.renewals()
        return {"spend_30d": round(fsum(daily)), "daily": daily, "findings": found,
                "savings_monthly": spend.savings_total(found), "keys": rows, "renewals": renew,
                "commit": spend.commit_case(daily), "plan": brief.two_weeks(found, renew, devices),
                "log": self.log[-12:][::-1]}

    def request(self, person: str, text: str, visitor: str = "") -> dict:
        read = agent.read_request(text, visitor)
        verdict = agent.decide(person, read["fields"], bool(read["removed"]))
        rid = len(self.requests) + 1
        req = {"id": rid, "person": person, "read": read, "verdict": verdict, "key": None,
               "state": verdict["decision"]}
        if verdict["decision"] == "issue":
            req["key"] = self._issue(verdict["grant"])
            req["state"] = "issued"
        self.requests[rid] = req
        self.note(f"request {rid} from {person}: {req['state']} ({'; '.join(verdict['reasons'])})")
        return req

    def approve(self, rid: int, approver: str) -> dict:
        req = self.requests.get(rid)
        if not req or req["state"] != "needs_approval":
            raise ValueError("nothing to approve")
        if approver == req["person"] or approver != req["verdict"]["approver"]:
            self.note(f"request {rid}: approval by {approver} refused")
            raise PermissionError(f"only {req['verdict']['approver']} can approve this")
        req["key"] = self._issue(req["verdict"]["grant"])
        req["state"] = "issued"
        self.note(f"request {rid}: approved by {approver}")
        return req

    def _issue(self, grant: dict) -> str:
        kid = f"gk-{grant['project']}-{grant['owner']}-{len(self.keys) + 1}"
        self.keys[kid] = {"id": kid, "owner": grant["owner"], "project": grant["project"],
                          "monthly_limit": grant["monthly_limit"], "models": grant["models"], "status": "active",
                          "expires": (data.TODAY + timedelta(days=grant["days"])).isoformat(), "batchable": False}
        self.note(f"issued {kid}: {grant['models'][0]}, ${grant['monthly_limit']:,.0f}/month, {grant['days']} days")
        return kid

    def call(self, kid: str, model: str, usd: float) -> dict:
        k = self.keys.get(kid)
        spent = spend.month_total(spend.by_key(self.usage).get(kid, [])) if k else 0
        if not k:
            res = (401, "unknown key")
        elif k["status"] != "active":
            res = (401, f"key {k['status']}")
        elif model not in k["models"]:
            res = (403, f"key is scoped to {', '.join(k['models'])}")
        elif k["monthly_limit"] is not None and spent + usd > k["monthly_limit"]:
            res = (429, f"monthly limit ${k['monthly_limit']:,.0f} reached (spent ${spent:,.0f})")
        else:
            res = (200, "allowed")
        self.note(f"gateway {kid} {model}: {res[0]} {res[1]}")
        return {"status": res[0], "reason": res[1]}

    def offboard_plan(self, person: str) -> dict:
        return offboard.plan(person, self.keys, self.accounts, self.direct)

    def offboard_run(self, person: str, approver: str) -> dict:
        if approver == person or approver not in ("sam", "lena"):
            raise PermissionError("offboarding is approved by sam (security) or lena (operations), never the person leaving")
        result = offboard.execute(person, self.keys, self.accounts, self.direct)
        self.offboarded[person] = data.TODAY
        self.note(f"offboarded {person} (approved by {approver}): {len(result['live_after'])} live credentials left")
        return result
