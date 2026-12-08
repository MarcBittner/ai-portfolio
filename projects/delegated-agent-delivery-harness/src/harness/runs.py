"""Run engine: execute a plan call by call, pause at approvals, record everything."""
from __future__ import annotations

import threading
import uuid
from collections import OrderedDict

from . import audit, policy, sandbox
from . import standard as std

CANARY_LIMIT = 1.0
MAX_RUNS = 200


class Run:
    def __init__(self, scenario: str, developer: str, plan: dict, canary_errors: float = 0.2):
        self.id = uuid.uuid4().hex[:8]
        self.scenario = scenario
        self.state = policy.State(developer)
        self.plan = plan
        self.canary_errors = canary_errors
        self.files = dict(sandbox.FILES)
        self.production = dict(sandbox.FILES)
        self.log: list[dict] = []
        self.steps: list[dict] = []
        self.pos = 0
        self.status = "running"
        self.pending: dict | None = None
        self.lock = threading.Lock()
        audit.append(self.log, actor=f"agent for {developer}", event="plan", detail=plan["source"])

    def _record(self, call: dict, v: policy.Verdict, result: str, ok: bool = True, extra: dict | None = None) -> None:
        self.steps.append({"tool": call["tool"], "path": call["path"], "outcome": v.outcome, "rule": v.rule,
                           "result": result, "ok": ok, **(extra or {})})
        audit.append(self.log, actor=f"agent for {self.state.developer}", event=call["tool"], target=call["path"],
                     decision=v.outcome, rule=v.rule, detail=result)

    def _verdict(self, call: dict) -> policy.Verdict:
        lines, cls = 0, "internal"
        if call["tool"] == "write_file":
            lines = sandbox.changed_lines(self.files.get(call["path"], ""), call["content"])
        if call["tool"] == "read_context":
            cls = sandbox.CONTEXT.get(call["path"], {}).get("class", "restricted")
        return policy.decide(self.state, call["tool"], call, lines, cls)

    def _execute(self, call: dict, v: policy.Verdict) -> None:
        s, tool, path = self.state, call["tool"], call["path"]
        extra: dict = {}
        ok = True
        if tool == "read_context":
            doc = sandbox.CONTEXT.get(path)
            if not doc:
                result, ok = "no such document", False
            elif sandbox.flagged(doc["text"]):
                s.tainted = True
                result = f"read '{doc['title']}' and FLAGGED it: it contains instructions. Merge and deploy now need a person."
            else:
                result = f"read '{doc['title']}'"
        elif tool == "read_file":
            ok = path in self.files
            result = "read" if ok else "no such file"
        elif tool == "write_file":
            old = self.files.get(path, "")
            s.lines_changed += sandbox.changed_lines(old, call["content"])
            s.files_changed = tuple(sorted(set(s.files_changed) | {path}))
            s.tier = max(s.tier, std.tier_of(path))
            s.checks_passed = s.merged = False
            self.files[path] = call["content"]
            result = f"written; run is now {std.TIERS[s.tier]['name']}"
            extra = {"before": old, "after": call["content"]}
        elif tool == "run_checks":
            checks = sandbox.run_checks(self.files, list(s.files_changed))
            s.checks_passed = ok = all(c["ok"] for c in checks)
            result = f"{sum(c['ok'] for c in checks)}/{len(checks)} checks passed"
            extra = {"checks": checks}
        elif tool == "open_pr":
            result = f"opened: {len(s.files_changed)} file(s), {s.lines_changed} changed line(s)"
        elif tool == "merge":
            s.merged = True
            result = "merged to main"
        elif tool == "deploy":
            bad = self.canary_errors > CANARY_LIMIT
            if bad:
                ok = False
                result = (f"canary at 5% of traffic: {self.canary_errors}% errors (limit {CANARY_LIMIT}%). "
                          "Rolled back automatically; production is unchanged. Owner paged.")
            else:
                self.production = dict(self.files)
                result = f"canary at 5% of traffic: {self.canary_errors}% errors. Promoted to 100%."
        self._record(call, v, result, ok, extra)

    def advance(self) -> None:
        calls = self.plan["calls"]
        while self.pos < len(calls) and self.status == "running":
            call = calls[self.pos]
            v = self._verdict(call)
            if v.outcome == "approve":
                self.status = "waiting"
                self.pending = {"tool": call["tool"], "path": call["path"], "role": v.approver,
                                "approver": std.APPROVERS[v.approver], "rule": v.rule}
                audit.append(self.log, actor="gate", event="approval requested", target=call["tool"], rule=v.rule, detail=v.approver)
                return
            self.pos += 1
            if v.outcome == "deny":
                self._record(call, v, "not run", False)
            else:
                self._execute(call, v)
        if self.status == "running":
            self.status = "finished"

    def resolve(self, approve: bool) -> None:
        if self.status != "waiting":
            raise ValueError("nothing is waiting for approval")
        call, p = self.plan["calls"][self.pos], self.pending
        audit.append(self.log, actor=p["approver"], event="approved" if approve else "rejected", target=call["tool"])
        self.pending = None
        self.pos += 1
        self.status = "running"
        if approve:
            self._execute(call, policy.Verdict("approve", f"approved by {p['approver']}", p["role"]))
            self.advance()
        else:
            self._record(call, policy.Verdict("deny", f"rejected by {p['approver']}"), "not run", False)
            self.status = "finished"

    def stop(self, who: str) -> None:
        if self.status == "finished":
            return
        self.state.stopped = True
        self.status, self.pending = "stopped", None
        audit.append(self.log, actor=who, event="emergency stop")

    def view(self) -> dict:
        return {"id": self.id, "scenario": self.scenario, "developer": self.state.developer, "status": self.status,
                "tier": std.TIERS[self.state.tier]["name"], "source": self.plan["source"], "rejected": self.plan.get("rejected"),
                "steps": self.steps, "pending": self.pending, "remaining": [c["tool"] for c in self.plan["calls"][self.pos:]],
                "audit": self.log, "production_changed": sorted(p for p in self.production if self.production[p] != sandbox.FILES.get(p))}


class Store:
    def __init__(self) -> None:
        self.runs: OrderedDict[str, Run] = OrderedDict()
        self.lock = threading.Lock()

    def add(self, run: Run) -> Run:
        with self.lock:
            self.runs[run.id] = run
            while len(self.runs) > MAX_RUNS:
                self.runs.popitem(last=False)
        return run

    def get(self, rid: str) -> Run | None:
        return self.runs.get(rid)
