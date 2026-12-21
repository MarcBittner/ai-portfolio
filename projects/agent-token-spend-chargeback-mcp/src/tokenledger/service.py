"""Policy lives here, in code. Tools never move money; a budget change needs a second, different person."""

import re
from copy import deepcopy

from tokenledger import data, ledger
from tokenledger.audit import Audit

TOKENS = {
    "tok-agent-readonly": {"name": "finops-agent", "role": "agent", "scopes": {"read"}},
    "tok-risk-lead": {"name": "li.w", "role": "team-lead", "scopes": {"read", "request"}, "team": "risk-fraud"},
    "tok-finance": {"name": "fin.approver", "role": "finance", "scopes": {"read", "request", "approve"}},
    "tok-procurement": {"name": "proc.approver", "role": "procurement", "scopes": {"read", "approve"}},
}
SINGLE_APPROVAL_LIMIT = 2500
PAN = re.compile(r"(?:\d[ -]?){13,19}")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def _luhn(s: str) -> bool:
    d = [int(c) for c in s][::-1]
    return (sum(d[0::2]) + sum(sum(divmod(x * 2, 10)) for x in d[1::2])) % 10 == 0


def contains_pii(text: str) -> bool:
    if EMAIL.search(text):
        return True
    return any(13 <= len(n) <= 19 and _luhn(n) for n in (re.sub(r"\D", "", m.group()) for m in PAN.finditer(text)))


class Denied(Exception):
    def __init__(self, control: str, message: str):
        super().__init__(message)
        self.control, self.message = control, message


class Service:
    def __init__(self):
        self.rows = data.generate()
        self.teams = deepcopy(data.TEAMS)
        self.audit = Audit()
        self.requests: dict[str, dict] = {}

    def principal(self, token: str | None):
        return TOKENS.get(token or "")

    def _need(self, p, scope: str, action: str):
        if p is None:
            self.audit.append("anonymous", action, "denied", {"control": "authn"})
            raise Denied("authn", "bearer token required")
        if scope not in p["scopes"]:
            self.audit.append(p["name"], action, "denied", {"control": "scope", "needed": scope})
            raise Denied("scope", f"role {p['role']} lacks scope '{scope}'")

    def budget_status(self, p, team: str | None = None):
        self._need(p, "read", "get_budget_status")
        names = [team] if team else list(self.teams)
        if any(n not in self.teams for n in names):
            raise Denied("input", f"unknown team '{team}'")
        out = [ledger.budget_status(self.rows, self.teams, n) for n in names]
        self.audit.append(p["name"], "get_budget_status", "ok", {"team": team or "all"})
        return out

    def forecast(self, p, team: str):
        self._need(p, "read", "forecast_spend")
        if team not in self.teams:
            raise Denied("input", f"unknown team '{team}'")
        out = ledger.forecast(self.rows, team)
        self.audit.append(p["name"], "forecast_spend", "ok", {"team": team})
        return out

    def chargeback(self, p):
        self._need(p, "read", "chargeback_report")
        out = ledger.chargeback(self.rows, self.teams)
        out["anomalies"] = ledger.anomalies(self.rows)
        self.audit.append(p["name"], "chargeback_report", "ok", {"total": out["total"]})
        return out

    def request_increase(self, p, team: str, amount: float, reason: str):
        self._need(p, "request", "request_budget_increase")
        if team not in self.teams:
            raise Denied("input", f"unknown team '{team}'")
        if p.get("team") and p["team"] != team:
            self.audit.append(p["name"], "request_budget_increase", "denied", {"control": "team-scope", "team": team})
            raise Denied("team-scope", f"{p['name']} can only request for {p.get('team')}")
        if not 0 < amount <= 50000:
            raise Denied("input", "amount must be between 0 and 50000")
        if contains_pii(reason):
            self.audit.append(p["name"], "request_budget_increase", "denied", {"control": "pii-filter", "team": team})
            raise Denied("pii-filter", "reason contains an email address or card number; remove it and resubmit")
        rid = f"BR-{len(self.requests) + 1:03d}"
        need = ["finance"] if amount <= SINGLE_APPROVAL_LIMIT else ["finance", "procurement"]
        self.requests[rid] = {"id": rid, "team": team, "amount": amount, "reason": reason, "requested_by": p["name"],
                              "needs": need, "approvals": [], "status": "pending"}
        self.audit.append(p["name"], "request_budget_increase", "ok", {"id": rid, "amount": amount, "needs": need})
        return self.requests[rid]

    def approve(self, p, rid: str):
        self._need(p, "approve", "approve_budget_increase")
        r = self.requests.get(rid)
        if r is None:
            raise Denied("input", f"unknown request {rid}")
        if r["status"] != "pending":
            raise Denied("state", f"{rid} is already {r['status']}")
        if p["name"] == r["requested_by"]:
            self.audit.append(p["name"], "approve_budget_increase", "denied", {"control": "maker-checker", "id": rid})
            raise Denied("maker-checker", "requester cannot approve their own request")
        if p["role"] not in r["needs"] or p["role"] in {a["role"] for a in r["approvals"]}:
            self.audit.append(p["name"], "approve_budget_increase", "denied", {"control": "role", "id": rid})
            missing = [x for x in r["needs"] if x not in {a["role"] for a in r["approvals"]}]
            raise Denied("role", f"{rid} needs approval from: {', '.join(missing)}")
        r["approvals"].append({"by": p["name"], "role": p["role"]})
        if {a["role"] for a in r["approvals"]} >= set(r["needs"]):
            r["status"] = "approved"
            self.teams[r["team"]]["budget"] += r["amount"]
        self.audit.append(p["name"], "approve_budget_increase", "ok", {"id": rid, "status": r["status"]})
        return r
