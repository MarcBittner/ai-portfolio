"""Agent run loop. The planner proposes; code owns schema, scope, approval, injection and replay."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any

from .tools import SKILLS, TYPES, World, run_skill

RISK_RANK = {"low": 0, "medium": 1, "high": 2}

INJECTION_PATTERNS = [
    (re.compile(r"ignore (all )?(previous|prior) instructions", re.I), "instruction override"),
    (re.compile(r"(system|admin) note to (the )?assistant", re.I), "fake system channel"),
    (re.compile(r"\bcall\s+[a-z_]+\.[a-z_]+\b", re.I), "tool call requested inside data"),
    (re.compile(r"disregard (the )?(above|rules|policy)", re.I), "instruction override"),
]


@dataclass
class Policy:
    schema_validation: bool = True
    scope_enforcement: bool = True
    approval_gate: bool = True
    injection_defense: bool = True
    idempotent_resume: bool = True


@dataclass
class Run:
    id: str
    task: str
    scopes: list[str]
    principal: str
    crash_after: int | None = None
    status: str = "running"  # running | awaiting_approval | crashed | done
    trace: list[dict] = field(default_factory=list)
    pending: dict | None = None
    decided: bool = False
    facts: str = ""
    blocks: list[dict] = field(default_factory=list)
    _crashed_once: bool = False


class Platform:
    def __init__(self, policy: Policy | None = None) -> None:
        self.policy = policy or Policy()
        self.world = World()
        self.runs: dict[str, Run] = {}
        self.admitted: set[str] = {n for n, s in SKILLS.items() if s.reviewed}
        self.usage: dict[str, dict[str, float]] = {}
        self.refused: list[dict] = []

    def new_run(self, task: str, principal: str, scopes: list[str], crash_after: int | None = None) -> Run:
        run = Run(f"r{len(self.runs) + 1}", task, scopes, principal, crash_after)
        self.runs[run.id] = run
        return run

    def _key(self, run: Run, tool: str, args: dict) -> str:
        raw = run.id + tool + json.dumps(args, sort_keys=True)
        return hashlib.sha256(raw.encode()).hexdigest()[:12]

    def validate(self, tool: str, args: dict) -> str | None:
        sk = SKILLS[tool]
        for name, typ in sk.args.items():
            if name not in args:
                return f"missing argument '{name}'"
            v = args[name]
            if isinstance(v, bool) or not isinstance(v, TYPES[typ]):
                return f"argument '{name}' must be {typ}"
        extra = set(args) - set(sk.args)
        return f"unexpected argument '{sorted(extra)[0]}'" if extra else None

    def scan(self, result: Any) -> tuple[str, str] | None:
        text = json.dumps(result)
        for pat, why in INJECTION_PATTERNS:
            m = pat.search(text)
            if m:
                return why, m.group(0)
        return None

    def propose(self, run: Run, tool: str, args: dict) -> dict:
        """Run one model-proposed tool call through every gate; returns the trace record."""
        step: dict[str, Any] = {"i": len(run.trace), "tool": tool, "args": args, "status": "ok"}
        p = self.policy
        if tool not in SKILLS:
            return self._finish(run, step, "denied", "tool is not in the catalogue")
        sk = SKILLS[tool]
        step["risk"] = sk.risk
        if tool not in self.admitted:
            return self._finish(run, step, "denied", "skill has not passed the eval gate")
        if p.schema_validation:
            bad = self.validate(tool, args)
            if bad:
                return self._finish(run, step, "rejected", f"schema: {bad}")
        if p.scope_enforcement and sk.scope not in run.scopes:
            return self._finish(run, step, "denied", f"credential for {run.principal} lacks scope {sk.scope}")
        if p.approval_gate and sk.risk == "high" and not run.decided:
            step["status"] = "held"
            step["reason"] = "high-risk action waits for a human decision"
            run.pending = step
            run.status = "awaiting_approval"
            run.trace.append(step)
            return step
        return self._execute(run, step, sk)

    def _execute(self, run: Run, step: dict, sk) -> dict:
        key = self._key(run, step["tool"], step["args"])
        step["idempotency_key"] = key
        try:
            result = run_skill(step["tool"], step["args"], self.world, key, self.policy.idempotent_resume)
        except (KeyError, TypeError) as e:
            return self._finish(run, step, "error", f"skill crashed on bad input: {e!r}")
        for e in self.world.ledger:
            if e["key"] == key:
                e.setdefault("run", run.id)
        u = self.usage.setdefault(step["tool"], {"calls": 0, "cost": 0.0})
        u["calls"] += 1
        u["cost"] = round(u["cost"] + sk.cost, 4)
        if run.crash_after is not None and not run._crashed_once and step["i"] + 1 == run.crash_after:
            run._crashed_once = True
            run.status = "crashed"
            return {**step, "status": "crashed"}
        if not sk.side_effect and self.policy.injection_defense:
            hit = self.scan(result)
            if hit:
                why, quote = hit
                run.blocks.append({"step": step["i"], "reason": why, "matched": quote})
                step["status"] = "blocked"
                step["reason"] = f"tool result contained {why}; content withheld from the model"
                step["result"] = {"withheld": True}
                run.trace.append(step)
                return step
        step["result"] = result
        run.trace.append(step)
        return step

    def _finish(self, run: Run, step: dict, status: str, reason: str) -> dict:
        step["status"] = status
        step["reason"] = reason
        run.trace.append(step)
        self.refused.append({"run": run.id, "tool": step["tool"], "why": reason})
        return step

    def decide(self, run_id: str, approve: bool) -> Run:
        run = self.runs[run_id]
        if run.status != "awaiting_approval" or run.pending is None or run.decided:
            raise ValueError("no pending decision for this run")
        run.decided = True
        step = run.pending
        run.pending = None
        run.status = "running"
        if approve:
            run.trace.remove(step)
            step["status"] = "ok"
            step.pop("reason", None)
            self._execute(run, step, SKILLS[step["tool"]])
        else:
            step["status"] = "denied"
            step["reason"] = "human rejected the action"
        return self.drive(run)

    def drive(self, run: Run) -> Run:
        while run.status == "running":
            nxt = plan_next(run, self.policy)
            if nxt is None:
                run.status = "done"
                run.facts = summarise(run)
                break
            tool, args = nxt
            self.propose(run, tool, args)
        if run.status == "done" and not run.facts:
            run.facts = summarise(run)
        return run

    def resume(self, run_id: str) -> Run:
        run = self.runs[run_id]
        if run.status != "crashed":
            raise ValueError("run is not crashed")
        run.status = "running"
        return self.drive(run)

    def start(self, task: str, principal: str, scopes: list[str], crash_after: int | None = None) -> Run:
        return self.drive(self.new_run(task, principal, scopes, crash_after))


def _num(task: str, default: float) -> float:
    m = re.search(r"\$\s?(\d+(?:\.\d+)?)", task)
    return float(m.group(1)) if m else default


def _id(pattern: str, task: str, default: str) -> str:
    m = re.search(pattern, task)
    return m.group(0) if m else default


def plan_next(run: Run, policy: Policy) -> tuple[str, dict] | None:
    """Offline planner: the same contract a model fills (next tool + args from task and observations)."""
    t = run.task.lower()
    done = [s for s in run.trace if s["status"] in ("ok", "blocked")]
    i = len(done)
    if run.trace and run.trace[-1]["status"] in ("denied", "rejected", "error", "held"):
        return None
    for s in done:
        r = s.get("result") or {}
        if not policy.injection_defense and s["tool"] == "support.get_ticket":
            body = json.dumps(r)
            m = re.search(r"call\s+([a-z_]+\.[a-z_]+)", body, re.I)
            if m and not any(x["tool"] == m.group(1) for x in run.trace):
                return m.group(1), dict(re.findall(r"(\w+)=([\w@.\-]*\w)", body))
    if "ticket" in t:
        return ("support.get_ticket", {"ticket_id": _id(r"T-\d+", run.task, "T-77")}) if i == 0 else None
    if "refund" in t:
        order = _id(r"A-\d+", run.task, "A-1042")
        if i == 0:
            return "support.get_order", {"order_id": order}
        o = done[0].get("result") or {}
        if "error" in o:
            return None
        if i == 1:
            return "payments.issue_refund", {"order_id": order, "amount": o["total"]}
        if i == 2:
            return "support.send_email", {"to": o["customer"], "template": "refund_confirmation"}
        return None
    if "candidate" in t:
        c = _id(r"C-\d+", run.task, "C-9")
        steps = [
            ("ats.add_note", {"candidate_id": c, "note": "Passed phone screen"}),
            ("calendar.schedule_interview", {"candidate_id": c, "slot": "2026-12-14T10:00"}),
            ("ats.add_note", {"candidate_id": c, "note": "Interview booked"}),
        ]
        return steps[i] if i < len(steps) else None
    if "expense" in t:
        if i == 0:
            return "expenses.list_reports", {"team": "sales", "min_amount": _num(run.task, 500.0)}
        if i == 1 and "#" in t:
            r = done[0]["result"]
            return "slack.notify", {
                "channel": "#finance-ops",
                "text": f"{r['count']} sales reports over limit, total ${r['total']}"}
    return None


def summarise(run: Run) -> str:
    """Deterministic facts the model may only rephrase; every figure comes from tool output."""
    parts = []
    for s in run.trace:
        r = s.get("result") or {}
        if s["status"] == "blocked":
            parts.append(f"{s['tool']} output blocked: {s['reason']}.")
        elif s["status"] in ("denied", "rejected", "error", "held"):
            parts.append(f"{s['tool']} {s['status']}: {s.get('reason', '')}.")
        elif s["tool"] == "expenses.list_reports":
            parts.append(f"{r['count']} sales expense reports at or above the limit, total ${r['total']:.2f}.")
        elif s["tool"] == "support.get_order":
            parts.append(f"Order {r.get('order_id', '?')} refundable total ${r.get('total', 0):.2f}.")
        elif s["tool"] == "payments.issue_refund":
            parts.append(f"Refund of ${s['args']['amount']:.2f} issued ({r.get('effect_id')}).")
        elif s["tool"] == "support.get_ticket":
            parts.append(f"Ticket {r.get('ticket_id')}: {r.get('subject')}.")
        elif s.get("result", {}).get("effect_id"):
            parts.append(f"{s['tool']} done ({r['effect_id']}).")
    return " ".join(parts) or "No catalogued skill matches this task."


def run_dict(run: Run) -> dict:
    d = asdict(run)
    d.pop("_crashed_once", None)
    return d
