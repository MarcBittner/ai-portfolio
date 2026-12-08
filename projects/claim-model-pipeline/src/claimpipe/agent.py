"""Release investigator: the model picks which tool to read next and writes the summary.

A pick that is not an unread tool is replaced by the rule order, and a summary that states a number
absent from the evidence is discarded. Both replacements are shown in the trace.
"""

from __future__ import annotations

import json
import re

from . import llm, mcp
from .pipeline import run

ORDER = ("get_diff", "get_iam_scan", "get_eval", "get_canary")
PICK = "You investigate a software release. Reply with exactly one tool name from the list, nothing else."
SUM = "You write for an on-call engineer. In at most two short sentences say why the release is in this state and what to do next. Use only the facts."


def _brief(name: str, out: dict) -> str:
    if name == "get_diff":
        return out["diff"]
    if "skipped" in out:
        return "not run"
    return "passed" if out["passed"] else "FAILED: " + "; ".join(out["findings"][:3])


def next_action(result: dict) -> str:
    return {None: "A second person should review and approve.", "iam-scan": "Narrow the IAM statement and close the open rule, then re-run.",
            "eval": "Restore the lost terms and re-run the eval.", "canary": "Traffic is back on the baseline; cut latency before retrying."}[result["failed_stage"]]


def investigate(rid: str, visitor: str = "") -> dict:
    result = run(rid)
    seen: list[str] = []
    trace = []
    down = ""
    for _ in range(len(ORDER)):
        left = [t for t in ORDER if t not in seen]
        reply, label = ("", down) if down else llm.chat(PICK, f"Release state: {result['status']}. Read so far: {', '.join(seen) or 'nothing'}. Tools left: {', '.join(left)}.", 12, visitor)
        down = "" if reply else label
        picked = next((t for t in left if t in reply), None)
        tool = picked or left[0]
        seen.append(tool)
        trace.append({"tool": tool, "chosen_by": "model" if picked else "rule", "label": label, "observation": _brief(tool, mcp.call(tool, rid))})
        # Stop once the failing stage has been read together with the diff.
        if result["failed_stage"] and {"get_diff", "get_" + result["failed_stage"].replace("-", "_")} <= set(seen):
            break
    facts = f"State: {result['status']}. " + " ".join(f"{t['tool']}: {t['observation']}." for t in trace)
    found = next((s["findings"] for s in result["stages"] if not s["passed"]), [])
    fallback = f"{result['status'].replace('-', ' ').capitalize()}: {'; '.join(found[:2]) or 'all gates passed'}. {next_action(result)}"
    reply, label = ("", down) if down else llm.chat(SUM, json.dumps({"facts": facts, "suggested_next": next_action(result)}), 90, visitor)
    reply = reply[: reply.rfind(".") + 1] if "." in reply else reply
    if reply and set(re.findall(r"\d+", reply)) <= set(re.findall(r"\d+", facts)):
        summary, source = reply, label
    else:
        summary, source = fallback, f"{label}: reply rejected (number not in the evidence), rules used" if reply else label
    return {"release": rid, "status": result["status"], "trace": trace, "summary": summary, "summary_source": source}
