"""One guard run: plan, call bounded tools, record findings, verify each independently, collect evidence."""

import threading
import time
import uuid

from supplychain import checks, controls, estate
from supplychain.guard import DEFAULT_BUDGET, Blocked, Guard, Killed

SEV_WEIGHT = {"critical": 5, "high": 4, "medium": 3, "low": 2}


def prioritise(findings: list[dict]) -> list[dict]:
    """Risk reduction against friction. A control whose friction exceeds its risk by 2+ is deferred."""
    rows = []
    for f in findings:
        w = SEV_WEIGHT[f["severity"]]
        decision = ("defer: friction outweighs risk reduction" if f["friction"] - w >= 2
                    else "this sprint" if w >= 4 else "next sprint")
        rows.append({"id": f["id"], "title": f["title"], "severity": f["severity"], "control": f["control"],
                     "risk_reduction": w, "friction": f["friction"], "score": w * 2 - f["friction"],
                     "decision": decision, "fix": f["fix"]})
    rows.sort(key=lambda r: (r["decision"].startswith("defer"), -r["score"], r["id"]))
    return rows


class Run:
    def __init__(self, scope=None, budget: int = DEFAULT_BUDGET):
        self.id = uuid.uuid4().hex[:8]
        kw = {"budget": budget}
        if scope is not None:
            kw["scope"] = frozenset(scope)
        self.guard = Guard(**kw)
        self.events: list[dict] = []
        self.findings: list[dict] = []
        self.cleared: list[dict] = []
        self.support: dict[str, list[dict]] = {}
        self.status = "running"
        self.after_step = None
        self._lock = threading.Lock()

    def emit(self, kind: str, **data) -> None:
        with self._lock:
            self.events.append({"n": len(self.events), "t": kind, **data})

    def tool(self, name: str, scope: str, **args) -> dict:
        try:
            self.guard.authorize(name, scope)
        except Blocked as e:
            self.emit("blocked", tool=name, scope=scope, code=e.code, reason=e.reason)
            raise
        res = estate.call(name, scope, **args)
        n = len(res.get("files", res.get("records", [])))
        self.emit("tool", tool=name, scope=scope, returned=n)
        if self.after_step:
            self.after_step(self)
        return res

    def execute(self, step_delay: float = 0.0) -> "Run":
        self.emit("plan", checks=[{"id": c, "name": n} for c, n, _ in checks.CHECKS],
                  budget=self.guard.budget, scope=sorted(self.guard.scope))

        def paced(name, scope, **args):
            if step_delay:
                time.sleep(step_delay)
            return self.tool(name, scope, **args)

        try:
            for cid, name, fn in checks.CHECKS:
                self.emit("check", id=cid, name=name)
                found, cleared = fn(paced)
                for f in found:
                    f["id"] = f["check"] if not any(x["id"] == f["check"] for x in self.findings) \
                        else f"{f['check']}-{sum(x['check'] == f['check'] for x in self.findings) + 1}"
                    f["verified"] = self.verify(f)
                    self.findings.append(f)
                    self.emit("finding", id=f["id"], severity=f["severity"], title=f["title"],
                              verified=f["verified"])
                for c in cleared:
                    self.cleared.append(c)
                    self.emit("cleared", **c)
            self.emit("check", id="EVID", name="Collect SOC 2 evidence records")
            self.support = controls.support(paced("compliance_records", estate.PIPE)["records"])
            self.emit("evidence", controls=sorted(self.support))
            self.status = "complete"
        except Killed:
            self.status = "killed"
            self.emit("killed", reason="kill switch set; run stopped with partial results")
        except Blocked as e:
            self.status = f"stopped:{e.code}"
            self.emit("stopped", reason=e.reason)
        self.emit("done", status=self.status, findings=len(self.findings), calls=self.guard.calls)
        return self

    def verify(self, finding: dict) -> bool:
        ok = all(estate.resolve(e) == e["excerpt"] for e in finding["evidence"])
        self.emit("verify", id=finding["id"], ok=ok, evidence=len(finding["evidence"]))
        return ok

    def snapshot(self, since: int = 0) -> dict:
        with self._lock:
            ev = self.events[since:]
        return {"id": self.id, "status": self.status, "events": ev, "next": since + len(ev),
                "calls": self.guard.calls, "budget": self.guard.budget}

    def result(self) -> dict:
        return {"id": self.id, "status": self.status, "findings": self.findings, "cleared": self.cleared,
                "support": self.support, "work_queue": prioritise(self.findings), "audit": self.guard.audit,
                "calls": self.guard.calls, "budget": self.guard.budget}


RUNS: dict[str, Run] = {}


def start(step_delay: float = 0.12, **kw) -> Run:
    run = Run(**kw)
    while len(RUNS) >= 20:
        RUNS.pop(next(iter(RUNS)))
    RUNS[run.id] = run
    threading.Thread(target=run.execute, args=(step_delay,), daemon=True).start()
    return run
