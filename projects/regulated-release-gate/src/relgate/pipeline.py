"""Promotion dev -> staging -> prod with separation of duties and a hash-chained audit log."""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections import OrderedDict

from . import drill
from .policies import evaluate_change

STAGES = ["dev", "staging", "prod"]
# Invented directory; a real deployment takes the identity and role from SSO.
PEOPLE = {"dana": "engineer", "sam": "engineer", "lee": "engineer", "priya": "engineer", "omar": "secops"}


class GateError(Exception):
    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.message, self.status = message, status


def digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def verify_chain(entries: list[dict]) -> bool:
    prev = "0" * 64
    for e in entries:
        body = {k: v for k, v in e.items() if k != "hash"}
        if body.get("prev") != prev or digest(body) != e.get("hash"):
            return False
        prev = e["hash"]
    return True


class Run:
    def __init__(self, change: dict):
        self.change = change
        self.change_hash = digest(change)
        self.stage = "dev"
        self.approvals: dict[str, str] = {}
        self.drill: dict | None = None
        self.rolled_back = False
        self.audit: list[dict] = []
        self.review = {env: evaluate_change(change, env) for env in ("staging", "prod")}
        self.log("system", "submitted", f"{change.get('id')} by {change.get('author')}")

    @property
    def target(self) -> str | None:
        i = STAGES.index(self.stage)
        return STAGES[i + 1] if i + 1 < len(STAGES) else None

    def log(self, actor: str, action: str, detail: str):
        body = {"seq": len(self.audit) + 1, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "actor": actor, "action": action, "detail": detail, "change_hash": self.change_hash,
                "prev": self.audit[-1]["hash"] if self.audit else "0" * 64}
        self.audit.append({**body, "hash": digest(body)})

    def _refuse(self, actor: str, action: str, why: str):
        self.log(actor, f"refused {action}", why)
        raise GateError(why)

    def approve(self, person: str):
        if person not in PEOPLE:
            raise GateError("unknown person", 422)
        target = self.target
        if target is None or self.rolled_back:
            self._refuse(person, "approval", "nothing left to approve")
        if person == self.change.get("author"):
            self._refuse(person, "approval", "separation of duties: the author cannot approve their own change")
        if self.review[target]["blocked"]:
            self._refuse(person, "approval", f"policy blocks promotion to {target}; no approval can override it")
        needed = self.review[target]["required_approvals"]
        kind = "secops" if PEOPLE[person] == "secops" and "secops" in needed else "peer"
        if kind in self.approvals:
            self._refuse(person, "approval", f"the {kind} approval is already given by {self.approvals[kind]}")
        self.approvals[kind] = person
        self.log(person, "approved", f"{kind} approval for {target}")

    def promote(self, actor: str = "pipeline"):
        target = self.target
        if target is None or self.rolled_back:
            self._refuse(actor, "promotion", "nothing left to promote")
        review = self.review[target]
        if review["blocked"]:
            rules = sorted({f["rule"] for f in review["findings"] if f["severity"] == "block"})
            self._refuse(actor, "promotion", f"policy blocks {target}: {', '.join(rules)}")
        missing = [k for k in review["required_approvals"] if k not in self.approvals]
        if missing:
            self._refuse(actor, "promotion", f"{target} still needs {' and '.join(missing)} approval")
        self.stage, self.approvals = target, {}
        self.log(actor, "promoted", f"applied to {target} (simulated)")
        if target == "staging":
            self.drill = drill.run(self.change.get("drill", "healthy"))
            if self.drill["passed"]:
                self.log("drill", "soak passed", f"peak burn rate {self.drill['peak_burn_rate']}x")
            else:
                self.stage, self.rolled_back = "dev", True
                self.log("drill", "rolled back",
                         f"burn rate over {self.drill['threshold']}x at minute {self.drill['tripped_at_minute']}")

    def state(self) -> dict:
        return {"change": {k: self.change.get(k) for k in
                           ("id", "title", "author", "description", "scope", "rollback", "migration")},
                "change_hash": self.change_hash, "stage": self.stage, "target": self.target,
                "rolled_back": self.rolled_back, "approvals": self.approvals,
                "review": self.review[self.target or "prod"], "drill": self.drill, "audit": self.audit,
                "chain_ok": verify_chain(self.audit)}


def record(run: Run, summary: dict | None) -> str:
    c, review = run.change, run.review["prod"]
    lines = [f"# Change record {c.get('id')}: {c.get('title')}", "",
             f"- Author: {c.get('author')}", f"- Change hash (SHA-256): `{run.change_hash}`",
             f"- Stage reached: {run.stage}{' (rolled back)' if run.rolled_back else ''}",
             f"- Touches PHI: {'yes' if review['touches_phi'] else 'no'}",
             f"- Estimated cost change per month: ${review['cost_delta_month']}", "",
             "## Rollback plan", "", c.get("rollback") or "(none)", "", "## Policy findings (production)", ""]
    lines += [f"- {f['severity']} {f['rule']} `{f['address']}`: {f['title']}" for f in review["findings"]] or ["- none"]
    if summary:
        lines += ["", f"## Risk summary ({summary['label']})", "", summary["text"]]
    lines += ["", f"## Audit trail (chain {'verified' if verify_chain(run.audit) else 'BROKEN'})", ""]
    lines += [f"{e['seq']}. {e['at']} {e['actor']} {e['action']}: {e['detail']} `{e['hash'][:12]}`" for e in run.audit]
    return "\n".join(lines) + "\n"


class Store:
    def __init__(self, size: int = 200):
        self.size, self.lock = size, threading.Lock()
        self.runs: OrderedDict[str, Run] = OrderedDict()

    def put(self, session: str, run: Run):
        with self.lock:
            self.runs[session] = run
            self.runs.move_to_end(session)
            while len(self.runs) > self.size:
                self.runs.popitem(last=False)

    def get(self, session: str) -> Run:
        with self.lock:
            if session not in self.runs:
                raise GateError("load a change first", 404)
            return self.runs[session]
