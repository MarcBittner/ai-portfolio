"""Agent runtime: route, loop, approval gate, rollback, trace and cost.

Planners: "rule" (deterministic), "llm" (the model proposes each step through the shared
gateway and code checks it against the plan; the step that runs is always schema-valid),
"naive" (an intentionally weak variant: one call per request, used to show the eval gate).
"""

import json
import re
import time
import uuid

from agent_sandbox import llm, tools
from agent_sandbox.compose import compose, injection_flag
from agent_sandbox.planner import Plan, plan, rule_args
from agent_sandbox.sandbox import Sandbox
from agent_sandbox.trace import Trace, cost_usd, est_tokens

PLANNERS = ("rule", "llm", "naive")
MAX_QUESTION = 400
SYSTEM = ("You choose the next tool call for a dealership operations agent. Reply with "
          'JSON only: {"tool": "<name>", "args": {...}}.')


def _tool_brief() -> str:
    return "; ".join(f"{n}({', '.join(s['params'])})" for n, s in tools.TOOLS.items())


def _verdict(proposed: dict | None, tool: str, args: dict) -> str | None:
    if proposed is None:
        return None
    if proposed == {"tool": tool, "args": args}:
        return "model proposal matched the plan"
    bad = tools.validate(proposed["tool"], proposed["args"])
    shown = f"{proposed['tool']} {json.dumps(proposed['args'])}"
    if bad:
        return f"model proposed {shown}: rejected by schema ({bad}); plan step ran"
    return f"model proposed {shown}: differs from the plan; plan step ran"


class Runtime:
    def __init__(self) -> None:
        self.sb = Sandbox()
        self.proposals: dict[str, dict] = {}

    def reset(self) -> None:
        self.sb = Sandbox()
        self.proposals = {}

    def run(self, question: str, tenant: str, planner: str = "rule",
            visitor: str = "") -> dict:
        question = question.strip()[:MAX_QUESTION]
        tr = Trace(uuid.uuid4().hex)
        p = plan(question)
        history: list[dict] = []
        labels: list[str] = []
        agree = [0, 0]
        t0 = time.perf_counter()
        with tr.span("agent.request", "server", tenant=tenant, planner=planner,
                     route=p.route, intent=p.intent) as root:
            for i in range(len(p.steps)):
                if planner == "naive" and p.route == "agent" and i >= 1:
                    break
                args = rule_args(p, i, history)
                if args is None:
                    break
                proposed = None
                if planner == "llm" and p.route == "agent":
                    proposed = self._model_step(
                        tr, p, i, question, history, labels, visitor)
                    agree[1] += 1
                    agree[0] += int(proposed == {"tool": p.steps[i], "args": args})
                history.append(self._call(tr, tenant, p.steps[i], args, i, proposed))
            answer = compose(p, history, tenant)
            pending = self._propose(tenant, p, history)
            summary, status = None, "not requested"
            if planner == "llm" and p.route == "agent":
                summary, status = self._summarise(tr, question, answer, labels, visitor)
            root["steps"] = len(history)
        return {
            "id": tr.trace_id, "tenant": tenant, "question": question, "planner": planner,
            "intent": p.intent, "route": p.route, "tier": p.tier,
            "steps": [{k: h[k] for k in ("tool", "args", "ok", "error", "wire", "data",
                                         "protocol", "write", "plan_agreement",
                                         "model_proposal")}
                      for h in history],
            "answer": answer, "summary": summary, "summary_status": status,
            "injection_flag": injection_flag(history), "pending": pending,
            "model_agreement": {"agreed": agree[0], "of": agree[1]},
            "labels": sorted(set(labels)), "cost_usd": tr.total_cost(),
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "spans": tr.spans,
        }

    def _call(self, tr: Trace, tenant: str, tool: str, args: dict, i: int,
              proposed: dict | None) -> dict:
        spec = tools.TOOLS[tool]
        with tr.span(f"tool.{tool}", "client", tool=tool, protocol=spec["protocol"],
                     step=i, write=spec["write"]) as a:
            res = tools.call(self.sb, tenant, tool, args)
            a["http.status"] = res.wire.get("status", 0)
            a["ok"] = res.ok
        return {"tool": tool, "args": args, "ok": res.ok, "error": res.error,
                "data": res.data, "wire": res.wire, "protocol": spec["protocol"],
                "write": spec["write"],
                "plan_agreement": None if proposed is None else (
                    proposed == {"tool": tool, "args": args}),
                "model_proposal": _verdict(proposed, tool, args)}

    def _model_step(self, tr: Trace, p: Plan, i: int, question: str, history: list[dict],
                    labels: list[str], visitor: str) -> dict | None:
        seen = "; ".join(f"{h['tool']}->{'ok' if h['ok'] else 'error'}" for h in history)
        prompt = (f"Tools: {_tool_brief()}\nRequest: {question}\n"
                  f"Done so far: {seen or 'nothing'}\nNext call as JSON:")
        with tr.span("llm.plan_step", "client", step=i, model_tier=p.tier) as a:
            rep = llm.chat(SYSTEM, prompt, 60, visitor)
            if rep is None:
                a["status"] = "offline: rule step used"
                labels.append("offline (no model answered)")
                return None
            tin = rep.tok_in or est_tokens(SYSTEM + prompt)
            tout = rep.tok_out or est_tokens(rep.text)
            a.update(tokens_in=tin, tokens_out=tout, tier_answered=rep.tier,
                     cost_usd=cost_usd(p.tier, tin, tout))
            labels.append(f"{rep.tier}: {rep.label}")
        m = re.search(r"\{.*\}", rep.text, re.S)
        try:
            prop = json.loads(m.group(0)) if m else None
        except ValueError:
            prop = None
        if not isinstance(prop, dict) or not isinstance(prop.get("tool"), str):
            return None
        args = prop.get("args") if isinstance(prop.get("args"), dict) else {}
        return {"tool": prop["tool"], "args": args}

    def _summarise(self, tr: Trace, question: str, answer: str, labels: list[str],
                   visitor: str) -> tuple[str | None, str]:
        with tr.span("llm.summarise", "client", model_tier="small") as a:
            rep = llm.chat("Rewrite the facts as one plain sentence for a manager. Use only "
                           "numbers that appear in the facts.", f"Facts:\n{answer}", 80,
                           visitor)
            if rep is None:
                a["status"] = "offline"
                return None, "offline: deterministic answer shown"
            tin = rep.tok_in or est_tokens(answer)
            tout = rep.tok_out or est_tokens(rep.text)
            a.update(tokens_in=tin, tokens_out=tout,
                     cost_usd=cost_usd("small", tin, tout))
            labels.append(f"{rep.tier}: {rep.label}")
        text = rep.text.strip()
        allowed = set(re.findall(r"\d[\d,]*", answer))
        stray = [n for n in re.findall(r"\d[\d,]*", text) if n not in allowed]
        if stray or not text:
            return None, f"rejected: numbers not in the evidence ({', '.join(stray[:3])})"
        return text, f"accepted ({rep.tier})"

    def _propose(self, tenant: str, p: Plan, history: list[dict]) -> dict | None:
        if not history or not history[-1]["tool"].startswith("propose_"):
            return None
        w = history[-1]
        if not w["ok"]:
            return None
        pid = f"P-{len(self.proposals) + 1:04d}"
        rec = {"id": pid, "tenant": tenant, "tool": w["tool"], "args": w["args"],
               "preview": w["data"], "status": "pending", "tx": None}
        self.proposals[pid] = rec
        return rec

    def decide(self, pid: str, action: str) -> dict:
        rec = self.proposals.get(pid)
        if rec is None:
            raise KeyError(pid)
        if action == "approve" and rec["status"] == "pending":
            res = tools.execute_write(self.sb, rec["tenant"], rec["tool"], rec["args"])
            rec["status"] = "approved" if res.ok else "failed"
            rec["tx"] = res.data.get("tx")
            rec["result"] = res.data
            rec["wire"] = res.wire
        elif action == "reject" and rec["status"] == "pending":
            rec["status"] = "rejected"
        elif action == "rollback" and rec["status"] == "approved":
            st, body = self.sb.rest(rec["tenant"], "POST", f"/undo/{rec['tx']}")
            rec["status"] = "rolled_back" if st == 200 else "failed"
            rec["result"] = body
        else:
            raise ValueError(f"cannot {action} a proposal that is {rec['status']}")
        return rec
