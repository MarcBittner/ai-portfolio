"""Run one case. Each step gets only the fields it declares; anything else is refused and logged."""

from . import rules
from .data import CASES, WORKFLOWS


class Run:
    def __init__(self, workflow: str, case_id: str):
        self.workflow = workflow
        self.case = next(c for c in CASES[workflow] if c["id"] == case_id)
        self.steps = WORKFLOWS[workflow]["steps"]
        self.values = dict(self.case["values"])
        self.at = 0
        self.waiting: dict | None = None
        self.log: list[dict] = []
        self.done: list[dict] = []
        self.advance()

    def note(self, step: str, what: str, detail: str):
        self.log.append({"n": len(self.log) + 1, "step": step, "what": what, "detail": detail})

    def read(self, step: dict, field: str) -> str | None:
        if field not in step["reads"]:
            self.note(step["id"], "refused", f"asked for {field}; this step may read only {', '.join(step['reads'])}")
            return None
        return self.values.get(field)

    def _skip(self, s: dict) -> str:
        v = self.case["values"]
        if s["id"] in ("review", "outcome") and v.get("check_status") == "clear":
            return "result is clear"
        if s["id"] == "medical" and v.get("leave_type") != "medical":
            return "not a medical leave"
        if s["id"] == "payroll" and v.get("leave_type") == "vacation":
            return "paid leave, no pay change"
        if s["id"] == "chase" and v.get("check_status") != "pending":
            return "nothing is open"
        if s["id"] == "clear" and v.get("check_status") != "clear":
            return "result is not clear"
        return ""

    def advance(self):
        while self.waiting is None and self.at < len(self.steps):
            s = self.steps[self.at]
            skip = self._skip(s)
            if skip:
                self.note(s["id"], "skipped", skip)
                self.at += 1
                continue
            got = {f: self.read(s, f) for f in s["reads"]}
            missing = [f for f, v in got.items() if v is None]
            verdict, why = rules.classify(s)
            if missing:
                self.waiting = {"step": s["id"], "name": s["name"], "kind": "missing", "owner": s["owner"], "why": f"Missing: {', '.join(missing)}. A person fills the gap; the agent does not guess."}
                self.note(s["id"], "escalated", self.waiting["why"])
            elif verdict == rules.AGENT:
                self.finish(s, "agent")
            else:
                self.waiting = {"step": s["id"], "name": s["name"], "kind": verdict, "owner": s["owner"], "why": " ".join(why)}
                self.note(s["id"], "held", f"waiting for {s['owner']}")

    def finish(self, s: dict, by: str):
        for f in s["writes"]:
            self.values[f] = f"{f} from {s['system']}"
        self.done.append({"step": s["id"], "name": s["name"], "by": by, "minutes": s["minutes"]})
        self.note(s["id"], "done", "by the agent" if by == "agent" else f"by {by}")
        self.at += 1

    def decide(self, approve: bool):
        if not self.waiting:
            return
        s = self.steps[self.at]
        if self.waiting["kind"] == "missing" or not approve:
            self.note(s["id"], "stopped", f"{s['owner']} stopped the case here")
            self.at = len(self.steps)
            self.waiting = None
            return
        kind = self.waiting["kind"]
        self.waiting = None
        self.finish(s, f"{s['owner']} approving a draft" if kind == rules.DRAFT else s["owner"])
        self.advance()

    def probe(self, field: str):
        s = self.steps[min(self.at, len(self.steps) - 1)]
        if field in s["reads"]:
            self.note(s["id"], "allowed", f"{field} is in this step's scope")
        else:
            self.read(s, field)

    def state(self) -> dict:
        return {"workflow": self.workflow, "case": self.case["label"], "waiting": self.waiting, "done": self.done, "log": self.log,
                "finished": self.at >= len(self.steps) and self.waiting is None,
                "scope": self.steps[min(self.at, len(self.steps) - 1)]["reads"],
                "agent_minutes": sum(d["minutes"] for d in self.done if d["by"] == "agent")}
