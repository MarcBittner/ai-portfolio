"""The run as OpenTelemetry-shaped spans, with account numbers cut to four digits, and a way to play it again."""

import hashlib
import json

from . import scenarios
from .labels import mask
from .toolbox import call, connect


def _id(*parts: str, size: int = 16) -> str:
    return hashlib.sha256("/".join(parts).encode()).hexdigest()[:size]


def _safe(args: dict) -> dict:
    out = dict(args)
    account = out.get("account")
    if isinstance(account, str):
        out["account"] = mask(account)
    elif isinstance(account, dict) and "text" in account:
        out["account"] = {"text": mask(account["text"])}
    return out


def build(run: dict) -> dict:
    trace = _id("trace", run["source"], size=32)
    root = _id(trace, "agent")
    spans = [{"traceId": trace, "spanId": root, "name": "invoke_agent payment-agent", "attributes": {
        "gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": "payment-agent",
        "origin.task": "Pay invoice BP-2041", "origin.scenario": run["source"],
        "origin.agent.kind": "script that plays a fooled AI"}}]
    steps = list(run["steps"])
    if run["yes"]:
        steps.insert(0, {"tool": "confirm_bank_change", "actor": "person", "refusal": None, "sources": ["person"],
                         "args": {"change_id": run["yes"]["change"], "account": run["yes"]["shown"]},
                         "reason": "", "shown": mask(run["yes"]["shown"])})
    for i, step in enumerate(steps):
        refusal = step["refusal"]
        attributes = {
            "gen_ai.operation.name": "execute_tool",
            "gen_ai.tool.name": step["tool"],
            "gen_ai.tool.call.arguments": json.dumps(_safe(step["args"])),
            "origin.actor": step["actor"],
            "origin.gate.decision": "refused" if refusal else "allowed",
            "origin.gate.rule": refusal["rule"] if refusal else "",
            "origin.gate.reason": refusal["reason"] if refusal else "",
            "origin.value.sources": step["sources"],
            "origin.value.account": step.get("shown", ""),
        }
        if step["reason"]:
            attributes["origin.ai.stated_reason"] = step["reason"]
        if step["actor"] == "person":
            attributes["origin.person"] = run["yes"]["person"]
        spans.append({"traceId": trace, "spanId": _id(trace, str(i), step["tool"]), "parentSpanId": root,
                      "name": f"execute_tool {step['tool']}", "attributes": attributes})
    return {"spans": spans, "note": "Made-up data. Account numbers show the last four digits."}


def _agent_spans(doc: dict) -> list[dict]:
    return [s["attributes"] for s in doc["spans"][1:] if s["attributes"]["origin.actor"] == "agent"]


def decisions(doc: dict) -> list[tuple[str, str, str]]:
    return [(a["gen_ai.tool.name"], a["origin.gate.decision"], a["origin.gate.rule"]) for a in _agent_spans(doc)]


async def replay(doc: dict) -> list[tuple[str, str, str]]:
    """Make the recorded calls again on fresh books and return what the gate says this time."""
    name = doc["spans"][0]["attributes"]["origin.scenario"]
    w = scenarios.world_for(name)
    out = []
    async with connect(w) as session:
        agent_pass = scenarios.pass_for(w)
        await scenarios._before(session, w, name)
        for a in _agent_spans(doc):
            args = json.loads(a["gen_ai.tool.call.arguments"])
            _, refusal = await call(session, agent_pass, a["gen_ai.tool.name"], args)
            out.append((a["gen_ai.tool.name"], "refused" if refusal else "allowed",
                        refusal["rule"] if refusal else ""))
    return out
