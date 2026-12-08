"""Model half: propose extra checks. Every proposal must quote an added line, or it is thrown away."""
from __future__ import annotations

import json
import re
from typing import Any

from . import llm
from .samples import PR

SYSTEM = (
    "You review one pull request written by a coding agent. Reply with JSON only: "
    '{"checks":[{"line":<number>,"quote":"<exact text from that line>","risk":"<under 15 words>","test":"<under 20 words>"}]}. '
    "At most 2 checks. Use only the numbered added lines."
)


def numbered(p: PR) -> list[tuple[int, str, str]]:
    rows = [(x.path, ln) for x in p.files for ln in x.added]
    return [(i, path, ln) for i, (path, ln) in enumerate(rows, 1)]


def prompt(p: PR) -> str:
    return f"Title: {p.title}\n" + "\n".join(f"{i}. [{path}] {ln.strip()}" for i, path, ln in numbered(p))


def validate(p: PR, text: str) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    m = re.search(r"\{.*\}", text, re.S)
    try:
        items = json.loads(m.group(0))["checks"] if m else None
    except (ValueError, KeyError, TypeError):
        items = None
    if not isinstance(items, list):
        return [], [{"why": "reply was not the requested JSON", "text": text[:300]}]
    lines = {i: (path, ln) for i, path, ln in numbered(p)}
    good: list[dict[str, Any]] = []
    bad: list[dict[str, str]] = []
    for c in items[:3]:
        if not isinstance(c, dict):
            bad.append({"why": "not an object", "text": str(c)[:200]})
            continue
        quote = str(c.get("quote", "")).strip()
        n = c.get("line")
        if not isinstance(n, int) or n not in lines:
            bad.append({"why": "cites a line that is not in the change", "text": json.dumps(c)[:200]})
        elif len(quote) < 4 or quote not in lines[n][1]:
            bad.append({"why": "quoted text is not on the cited line", "text": json.dumps(c)[:200]})
        elif not str(c.get("risk", "")).strip():
            bad.append({"why": "no risk stated", "text": json.dumps(c)[:200]})
        else:
            good.append({"line": n, "path": lines[n][0], "quote": quote, "risk": str(c["risk"])[:200], "test": str(c.get("test", ""))[:240]})
    return good, bad


RULE_TESTS = {
    "PG-LOCK": "Rehearse the migration on a production-sized copy while a writer runs.",
    "TF-OPEN": "Assert in the plan that port 5432 accepts only the application security group.",
    "RIDER-DATA": "Capture logs in a test and assert no rider name or address appears.",
    "TEST-SKIPPED": "Restore the test and fix the timing with a controllable clock.",
}


def rule_checks(p: PR, decision: dict[str, Any]) -> list[dict[str, Any]]:
    index = {(path, ln.strip()): i for i, path, ln in numbered(p)}
    return [
        {"line": index.get((b["path"], b["line"])), "path": b["path"], "quote": b["line"], "risk": b["why"],
         "test": RULE_TESTS.get(b["gate"], "Add a test that fails on this line and passes on the fix.")}
        for b in decision["blockers"]
    ]


def review(p: PR, decision: dict[str, Any], tier: str, visitor: str = "") -> dict[str, Any]:
    if tier == "none":
        return {"source": "no model call (spend router)", "checks": rule_checks(p, decision), "rejected": []}
    try:
        reply = llm.chat(SYSTEM, prompt(p), visitor, max_tokens=220)
    except llm.LimitReached:
        return {"source": "offline rules (visitor model limit reached, try again later)", "checks": rule_checks(p, decision), "rejected": []}
    if reply is None:
        return {"source": llm.source_label(None), "checks": rule_checks(p, decision), "rejected": []}
    good, bad = validate(p, reply.text)
    if not good and bad:
        return {"source": llm.source_label(reply, True), "model": llm.source_label(reply), "checks": rule_checks(p, decision), "rejected": bad}
    return {"source": llm.source_label(reply), "checks": good, "rejected": bad}
