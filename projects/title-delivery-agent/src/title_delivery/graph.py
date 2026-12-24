"""The agent as a LangGraph graph: gather, plan, policy, approval, execute, verify."""

import time
from typing import TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from . import tools
from .planners import PLANNERS
from .world import RUNBOOK

AUTO_ACTIONS = {"shift_captions", "retry_transcode", "attach_audio", "request_asset"}


class State(TypedDict, total=False):
    event: dict
    planner: str
    evidence: dict
    proposal: dict
    decision: str
    reason: str
    outcome: str
    remaining: list
    spans: list


def policy(action: str, title: dict) -> tuple[str, str]:
    if action == "attach_audio" and not set(tools.missing_audio(title)) <= set(title["spare_audio"]):
        return "blocked", "There is no spare track for every missing language."
    if action == "hold_territory":
        return "approval", "Changing territories affects the contract with the platform."
    if action == "crop_artwork":
        return "approval", "Creative work needs a person to sign off."
    if title["premiere_in_h"] < 12 and action != "request_asset":
        return "approval", f"Premiere in {title['premiere_in_h']} hours: a person confirms."
    if action in AUTO_ACTIONS:
        return "auto", "Low risk and reversible."
    return "blocked", "Unknown action."


def build(titles: dict):
    def span(state: State, node: str, started: float, out: dict) -> list:
        ms = round((time.perf_counter() - started) * 1000, 3)
        return state.get("spans", []) + [{"node": node, "ms": ms, "output": out}]

    def gather(state: State):
        t0, tid = time.perf_counter(), state["event"]["title_id"]
        evidence = {"package": tools.check_package(titles, tid),
                    "rights": tools.check_rights(titles, tid)}
        return {"evidence": evidence, "spans": span(state, "gather", t0, evidence)}

    def plan(state: State):
        t0 = time.perf_counter()
        proposal = PLANNERS[state["planner"]](state["evidence"])
        proposal["runbook"] = RUNBOOK[proposal["action"]]
        return {"proposal": proposal, "spans": span(state, "plan", t0, proposal)}

    def gate(state: State):
        t0 = time.perf_counter()
        title = titles[state["event"]["title_id"]]
        decision, reason = policy(state["proposal"]["action"], title)
        out = {"decision": decision, "reason": reason}
        return {**out, "spans": span(state, "policy", t0, out)}

    def approval(state: State):
        answer = interrupt({"proposal": state["proposal"], "reason": state["reason"]})
        t0 = time.perf_counter()
        decision = "approved" if answer == "approve" else "rejected"
        return {"decision": decision, "spans": span(state, "approval", t0, {"human": decision})}

    def execute(state: State):
        t0, action = time.perf_counter(), state["proposal"]["action"]
        tools.apply_action(titles, state["event"]["title_id"], action)
        return {"spans": span(state, "execute", t0, {"applied": action})}

    def verify(state: State):
        t0 = time.perf_counter()
        remaining = tools.open_problems(titles[state["event"]["title_id"]])
        if state["decision"] in ("blocked", "rejected"):
            outcome = "escalated"
        elif state["proposal"]["action"] == "request_asset":
            outcome = "waiting on vendor"
        else:
            outcome = "fixed" if not remaining else "partly fixed"
        out = {"outcome": outcome, "remaining": remaining}
        return {**out, "spans": span(state, "verify", t0, out)}

    g = StateGraph(State)
    for name, fn in [("gather", gather), ("plan", plan), ("policy", gate),
                     ("approval", approval), ("execute", execute), ("verify", verify)]:
        g.add_node(name, fn)
    g.add_edge(START, "gather")
    g.add_edge("gather", "plan")
    g.add_edge("plan", "policy")
    g.add_conditional_edges(
        "policy", lambda s: s["decision"],
        {"auto": "execute", "approval": "approval", "blocked": "verify"})
    g.add_conditional_edges(
        "approval", lambda s: s["decision"], {"approved": "execute", "rejected": "verify"})
    g.add_edge("execute", "verify")
    g.add_edge("verify", END)
    return g.compile(checkpointer=MemorySaver())


