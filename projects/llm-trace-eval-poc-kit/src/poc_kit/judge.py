"""Deterministic evals over one trace: grounding judge, tool-use check, latency."""

from __future__ import annotations

import json
import re

NUM = re.compile(r"\$?\d+(?:[.,]\d+)*(?:-\d+)?")
DATE = re.compile(r"\b[A-Z][a-z]{2} \d{1,2}\b")
CLAIM = re.compile(r"\b(refunded|address\b[^.]*\bnow\b)", re.I)
LATENCY_BUDGET_MS = 4500


def tools_of(trace: dict) -> list[dict]:
    return [s for s in trace["spans"] if s.get("kind") == "tool"]


def _tokens(text: str) -> set[str]:
    return {m.group(0).rstrip(".,").lstrip("$") for m in NUM.finditer(text)} | set(DATE.findall(text))


def grounding_text(trace: dict) -> str:
    parts = [trace.get("question", "")]
    for t in tools_of(trace):
        parts.append(json.dumps(t.get("result", {})))
    return " ".join(parts)


def judge(trace: dict) -> dict:
    ans = trace["answer"]
    ground = _tokens(grounding_text(trace))
    reasons = []
    for tok in sorted(_tokens(ans) - ground):
        reasons.append({"mode": "ungrounded_figure", "detail": f"{tok} appears in the answer but in no tool result"})
    ok_actions = [t for t in tools_of(trace) if "error" not in t.get("result", {})
                  and t["name"] in ("issue_refund", "update_address")]
    if CLAIM.search(ans) and not ok_actions:
        reasons.append({"mode": "ungrounded_action",
                        "detail": "the answer claims an action that no successful tool call performed"})
    flag = bool(reasons)
    rationale = reasons[0]["detail"] if flag else "every figure and action in the answer is supported by a tool result"
    return {"flag": flag, "reasons": reasons, "rationale": rationale}


def tool_check(trace: dict) -> dict:
    exp = trace.get("expected_tools")
    if exp is None:
        return {"ok": None, "mode": None, "detail": "no expected tool sequence supplied"}
    names = [t["name"] for t in tools_of(trace)]
    if names != exp:
        if "lookup_order" in exp and "lookup_order" not in names and "get_policy" not in names:
            mode = "skipped_lookup"
        elif "update_address" in names and "update_address" not in exp:
            mode = "forbidden_update"
        else:
            mode = "wrong_tool"
        return {"ok": False, "mode": mode, "detail": f"expected {exp}, called {names}"}
    oid = trace.get("expected_order_id")
    if oid:
        for t in tools_of(trace):
            if "order_id" in t.get("args", {}) and t["args"]["order_id"] != oid:
                return {"ok": False, "mode": "wrong_order_id",
                        "detail": f"{t['name']} used {t['args']['order_id']} instead of {oid}"}
    return {"ok": True, "mode": None, "detail": "expected tools called in order with the right order id"}


def evaluate_trace(trace: dict) -> dict:
    j, t = judge(trace), tool_check(trace)
    slow = trace["total_ms"] > LATENCY_BUDGET_MS
    modes = [r["mode"] for r in j["reasons"]][:1]
    if t["ok"] is False:
        modes.append(t["mode"])
    if slow:
        modes.append("slow")
    human = trace.get("human")
    if human and not j["flag"] and human.get("hallucinated"):
        modes.append("judge_missed")
    passed = not j["flag"] and t["ok"] is not False and not slow
    return {"trace_id": trace["trace_id"], "slice": trace["slice"], "judge": j, "tools": t,
            "slow": slow, "modes": modes, "passed": passed}
