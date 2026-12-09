"""LangGraph workflow: scan -> write_test -> (proven?) -> write_patch -> verify -> hold for approval."""
from __future__ import annotations

import difflib
import time
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from . import gate, llm, sandbox
from .cases import Case

TEST_SYSTEM = ("You review Python for bugs. Check the code against the rule with awkward inputs: repeated items, remainders, "
               "retries, mixed categories. If one breaks the rule, reply with ONE test function in a python code block that asserts "
               "the result the RULE requires, so it fails on this code. Do not repeat the function. No imports. "
               "Only if no input can break the rule, reply NO BUG.")
PATCH_SYSTEM = ("You fix one Python function that currently breaks its rule, so your answer must differ from it. Reply with ONLY the corrected function in a python code block. "
                "Same name and parameters, no imports, no comments.")


class State(TypedDict, total=False):
    case: Case
    use_model: bool
    visitor: str
    steps: list
    test: str
    patch: str
    status: str


def _step(state: State, name: str, **data) -> list:
    return state.get("steps", []) + [{"step": name, **data}]


def _ask(state: State, system: str, prompt: str) -> tuple[llm.Reply | None, str]:
    if not state["use_model"]:
        return None, "offline reference (model switched off)"
    try:
        reply = llm.chat(system, prompt, state["visitor"], max_tokens=220)
    except llm.LimitReached as e:
        why = "model busy, run again shortly" if e.args[0] == "busy" else f"{e.args[0]} model allowance used up"
        return None, f"offline reference ({why})"
    return reply, llm.source_label(reply)


def _prompt(case: Case) -> str:
    return f"Rule: {case.rule}\n\n```python\n{case.source}```"


def scan(state: State) -> State:
    case = state["case"]
    res = sandbox.run(case.source, case.existing_tests)
    return {"steps": _step(state, "scan", title="Read the module and run its existing tests",
                           results=res, ok=sandbox.passed(res))}


def write_test(state: State) -> State:
    case = state["case"]
    reply, source = _ask(state, TEST_SYSTEM, _prompt(case))
    proposed = gate.only_tests(gate.extract_code(reply.text)) if reply else ""
    attempts = []
    if reply:
        verdict = gate.judge_test(case, proposed)
        attempts.append({"source": source, "code": proposed or reply.text[:200], **verdict})
        if verdict["ok"]:
            return {"test": proposed, "steps": _step(state, "test", title="Prove the bug with a failing test",
                                                     attempts=attempts, ok=True)}
    if case.has_defect:
        label = "offline reference (model test rejected)" if reply else source
        verdict = gate.judge_test(case, case.reference_test)
        attempts.append({"source": label, "code": case.reference_test, **verdict})
        return {"test": case.reference_test if verdict["ok"] else "",
                "steps": _step(state, "test", title="Prove the bug with a failing test", attempts=attempts,
                               ok=verdict["ok"])}
    if not attempts:
        attempts.append({"source": source, "code": "(no failing test)", "ok": False, "checks": []})
    return {"test": "", "status": "no_defect",
            "steps": _step(state, "test", title="No failing test: no change is proposed", attempts=attempts, ok=False)}


def write_patch(state: State) -> State:
    case = state["case"]
    prompt = f"{_prompt(case)}\nThis test fails:\n```python\n{state['test']}```"
    reply, source = _ask(state, PATCH_SYSTEM, prompt)
    attempts = []
    if reply:
        proposed = gate.extract_code(reply.text)
        verdict = gate.judge_patch(case, proposed, state["test"])
        attempts.append({"source": source, "code": proposed or reply.text[:200], **verdict})
        if verdict["ok"]:
            return {"patch": proposed, "steps": _step(state, "patch", title="Fix it and verify", attempts=attempts, ok=True)}
    label = "offline reference (model patch rejected)" if reply else source
    verdict = gate.judge_patch(case, case.reference, state["test"])
    attempts.append({"source": label, "code": case.reference, **verdict})
    return {"patch": case.reference if verdict["ok"] else "",
            "steps": _step(state, "patch", title="Fix it and verify", attempts=attempts, ok=verdict["ok"])}


def hold(state: State) -> State:
    case = state["case"]
    if not state.get("patch"):
        return {"status": "blocked"}
    diff = "".join(difflib.unified_diff(case.source.splitlines(True), state["patch"].splitlines(True),
                                        f"a/{case.system}/{case.function}.py", f"b/{case.system}/{case.function}.py"))
    need = approvals_needed(case)
    return {"status": "awaiting_approval",
            "steps": _step(state, "hold", title=f"Hold for {need} human approval{'s' if need > 1 else ''}", diff=diff, ok=True)}


def approvals_needed(case: Case) -> int:
    return 2 if case.risk == "money" else 1


def build():
    g = StateGraph(State)
    for name, fn in (("scan", scan), ("write_test", write_test), ("write_patch", write_patch), ("hold", hold)):
        g.add_node(name, fn)
    g.add_edge(START, "scan")
    g.add_edge("scan", "write_test")
    g.add_conditional_edges("write_test", lambda s: "write_patch" if s.get("test") else END, ["write_patch", END])
    g.add_edge("write_patch", "hold")
    g.add_edge("hold", END)
    return g.compile()


GRAPH = build()


def run(case: Case, use_model: bool, visitor: str = "") -> dict:
    t0 = time.monotonic()
    out = GRAPH.invoke({"case": case, "use_model": use_model, "visitor": visitor, "steps": []})
    return {"case": case.id, "status": out.get("status", "blocked"), "steps": out["steps"],
            "patch": out.get("patch", ""), "test": out.get("test", ""), "seconds": round(time.monotonic() - t0, 2)}
