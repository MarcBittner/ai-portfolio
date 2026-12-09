"""Triage first; only a proven regression gets a repair attempt."""
from __future__ import annotations

import difflib
import re
import time

from . import gate, llm
from .jobs import Job
from .triage import triage

SYSTEM = ("You repair a Python function so a failing CI test passes without breaking its stated rule. "
          "Reply with only the corrected code in one ```python block. No imports, no classes, no while loops.")

APPROVALS = {"low": 1, "standard": 1, "sensitive": 2}


def extract(text: str) -> str:
    m = re.search(r"```(?:python)?\s*\n(.*?)```", text, re.S)
    return (m.group(1) if m else text).strip() + "\n"


def diff(before: str, after: str) -> str:
    return "".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), "this commit", "proposed fix"))


def run(job: Job, use_model: bool = True, visitor: str = "") -> dict:
    start = time.monotonic()
    t = triage(job)
    result = {"job": job.id, **t, "attempts": [], "patch": None, "diff": "", "approvals_needed": 0, "note": ""}
    if t["cause"] != "regression":
        result["status"] = "no_code_change"
        result["seconds"] = round(time.monotonic() - start, 2)
        return result
    prompt = (f"Rule: {job.rule}\n\nCode:\n{job.head}\nTests:\n{job.tests}\nCI output:\n{job.log}")
    reply = None
    if use_model and llm.enabled():
        try:
            reply = llm.chat(SYSTEM, prompt, visitor)
        except llm.LimitReached as e:
            result["note"] = f"Shared model limit reached ({e.args[0]}). The prepared repair is shown."
    candidates = []
    if reply:
        candidates.append((llm.source_label(reply), extract(reply.text)))
    candidates.append(("prepared repair (not written by a model)", job.reference))
    for source, code in candidates:
        verdict = gate.judge(job, code)
        result["attempts"].append({"source": source, "code": code, **verdict})
        if verdict["ok"]:
            result.update(patch=code, diff=diff(job.head, code), approvals_needed=APPROVALS[job.risk])
            break
    result["status"] = "awaiting_approval" if result["patch"] else "escalated"
    result["seconds"] = round(time.monotonic() - start, 2)
    return result
