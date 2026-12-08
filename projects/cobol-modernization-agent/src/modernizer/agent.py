"""The LangGraph workflow: comprehend -> draft -> gate -> (repair | translate) -> human approval -> release."""

from __future__ import annotations

import re
import threading
import time
import uuid
from collections import OrderedDict
from typing import TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from . import cobol, gate, llm
from .programs import PROGRAMS
from .translate import translate

EXPLAIN_SYSTEM = "You explain legacy business rules to an engineering team. Plain English, at most 3 short sentences."
DRAFT_SYSTEM = ("Rewrite the COBOL as one Python function with the given signature. Use Decimal for all numbers. "
                "COBOL cuts extra decimals unless ROUNDED. No imports, no loops, no comments. Reply with code only.")

MODEL_BUDGET_S = 90


class State(TypedDict, total=False):
    program: str
    visitor: str
    use_model: bool
    deadline: float
    rules: list
    explanation: dict
    draft: str
    source: str
    report: dict
    attempts: list
    steps: list
    released: bool


def _step(state, node, note):
    return [*state.get("steps", []), {"node": node, "note": note}]


def _ask(state, system, prompt, max_tokens):
    if not state.get("use_model") or not llm.configured():
        return None, "model switched off" if llm.configured() else "no model gateway configured"
    left = state["deadline"] - time.time()
    if left < 5:
        return None, "model time budget for this run is used up"
    try:
        return llm.chat(system, prompt, state.get("visitor", ""), max_tokens, timeout=min(left, 45.0)), ""
    except llm.GatewayUnavailable as exc:
        return None, str(exc)[:160]


def _code(text: str) -> str:
    m = re.search(r"```(?:python)?\s*\n(.*?)(?:```|\Z)", text, re.S)
    body = m[1] if m else text
    start = body.find("def run")
    return body[start:].rstrip() + "\n" if start >= 0 else body


def comprehend(state: State):
    program = PROGRAMS[state["program"]]
    found = cobol.rules(program)
    reply, why = _ask(state, EXPLAIN_SYSTEM, program["source"], 120)
    explanation = reply or {"text": "No model answer; the rule table below is complete on its own.",
                            "tier": "none", "model": "", "label": why}
    return {"rules": found, "explanation": explanation, "attempts": [],
            "steps": _step(state, "comprehend", f"{len(found)} rules extracted by the parser, with line numbers")}


def draft(state: State):
    program = PROGRAMS[state["program"]]
    prompt = f"def run({', '.join(program['inputs'])}):\n\n{program['source']}"
    if state.get("attempts"):
        last = state["attempts"][-1]
        prompt += f"\n\nYour previous code was rejected:\n{last['source']}\n{gate.feedback(last['report'])}\nFix it."
    reply, why = _ask(state, DRAFT_SYSTEM, prompt, 320)
    if not reply:
        return {"draft": "", "steps": _step(state, "draft", f"skipped: {why}")}
    who = f"{reply['tier']} tier {reply['model']}".strip()
    return {"draft": _code(reply["text"]), "explanation": state["explanation"],
            "steps": _step(state, "draft", f"model draft from {who}")}


def check(state: State):
    program = PROGRAMS[state["program"]]
    if not state["draft"]:
        return {}
    report = gate.review(state["draft"], program)
    attempt = {"author": "model", "source": state["draft"], "report": report}
    note = "passed" if report["passed"] else "rejected: " + (gate.feedback(report).splitlines() or ["?"])[0]
    out = {"attempts": [*state["attempts"], attempt], "steps": _step(state, "gate", note)}
    if report["passed"]:
        out |= {"source": state["draft"], "report": report}
    return out


def route(state: State) -> str:
    if state.get("source"):
        return "propose"
    if state["draft"] and len(state["attempts"]) < 2:
        return "draft"
    return "translate"


def fallback(state: State):
    program = PROGRAMS[state["program"]]
    source = translate(program)
    report = gate.review(source, program)
    return {"source": source, "report": report,
            "attempts": [*state["attempts"], {"author": "deterministic translator", "source": source,
                                              "report": report}],
            "steps": _step(state, "translate", "deterministic translator used; same gate applied")}


def propose(state: State):
    p = state["report"]["parity"]
    return {"released": False,
            "steps": _step(state, "propose", f"{p['cases']} boundary cases match; waiting for a human")}


def release(state: State):
    return {"released": True, "steps": _step(state, "release", "approved by a human; slice may start in shadow mode")}


def _build():
    g = StateGraph(State)
    for name, fn in [("comprehend", comprehend), ("draft", draft), ("gate", check), ("translate", fallback),
                     ("propose", propose), ("release", release)]:
        g.add_node(name, fn)
    g.add_edge(START, "comprehend")
    g.add_edge("comprehend", "draft")
    g.add_edge("draft", "gate")
    g.add_conditional_edges("gate", route, ["propose", "draft", "translate"])
    g.add_edge("translate", "propose")
    g.add_edge("propose", "release")
    g.add_edge("release", END)
    return g.compile(checkpointer=MemorySaver(), interrupt_before=["release"])


GRAPH = _build()
_RUNS: OrderedDict[str, None] = OrderedDict()
_LOCK = threading.Lock()


def _config(run_id):
    return {"configurable": {"thread_id": run_id}}


def _view(run_id) -> dict:
    values = GRAPH.get_state(_config(run_id)).values
    return {"run_id": run_id, **{k: v for k, v in values.items() if k not in ("visitor", "draft", "deadline")}}


def start(program: str, use_model: bool = True, visitor: str = "") -> dict:
    run_id = uuid.uuid4().hex
    with _LOCK:
        _RUNS[run_id] = None
        while len(_RUNS) > 100:
            old, _ = _RUNS.popitem(last=False)
            GRAPH.checkpointer.delete_thread(old)
    GRAPH.invoke({"program": program, "use_model": use_model, "visitor": visitor, "source": "",
                  "deadline": time.time() + MODEL_BUDGET_S}, _config(run_id))
    return _view(run_id)


def approve(run_id: str) -> dict:
    if run_id not in _RUNS:
        raise KeyError(run_id)
    if GRAPH.get_state(_config(run_id)).next == ("release",):
        GRAPH.invoke(None, _config(run_id))
    return _view(run_id)


def roadmap() -> list[dict]:
    """Lowest money risk first; each slice is shadowed before it takes traffic."""
    order = sorted(PROGRAMS.items(), key=lambda kv: kv[1]["risk"])
    return [{"slice": i, "program": k, "title": p["title"], "traffic": p["traffic"], "risk": p["risk"],
             "rules": len(cobol.rules(p)), "boundary_cases": len(cobol.cases(p)),
             "exit_gate": "zero mismatches in boundary cases and two weeks of shadow runs",
             "rollback": f"route flag {k} back to the legacy job"}
            for i, (k, p) in enumerate(order, 1)]
