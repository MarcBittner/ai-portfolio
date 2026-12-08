"""Turns a task into a list of tool calls. Rules are the default; a gateway model may propose a plan that code then validates."""

from __future__ import annotations

import json
import re

from . import llm
from . import workspace as ws
from .schema import validate
from .tools import TOOLS

CH_RE = re.compile(r"#([a-z]{2,12})")


def rules_plan(task: str) -> list[dict]:
    refs = list(dict.fromkeys(ws.ID_RE.findall(task)))
    issues = [r for r in refs if r.startswith("ENG")]
    threads = [r for r in refs if r.startswith("T-")]
    low = task.lower()
    steps: list[dict] = []
    for i in issues:
        steps.append({"tool": "linear_get", "args": {"issue_id": i}})
    for t in threads:
        steps.append({"tool": "gmail_read", "args": {"thread_id": t}})
    if re.search(r"reply to|respond to|email", low) and threads:
        steps.append(
            {
                "tool": "gmail_send",
                "args": {
                    "to": "$from",
                    "subject": "$subject",
                    "body": "Hello, here is the latest: $draft We will confirm once it is resolved.",
                },
            }
        )
    for ch in CH_RE.findall(task):
        steps.append({"tool": "slack_post", "args": {"channel": ch, "text": "$draft"}})
    if re.search(r"mark .*(?:done|complete)", low):
        for i in issues:
            steps.append({"tool": "linear_update", "args": {"issue_id": i, "status": "Done"}})
    return steps


WRITE_INTENT = {
    "linear_update": re.compile(r"\b(?:mark|set|move|close|update)\b", re.I),
    "gmail_send": re.compile(r"\b(?:reply|respond|email|send)\b", re.I),
}


def validate_plan(steps: object, task: str = "") -> str | None:
    if not isinstance(steps, list) or not 1 <= len(steps) <= 6:
        return "plan must have 1 to 6 steps"
    for s in steps:
        if not isinstance(s, dict) or s.get("tool") not in TOOLS:
            return f"unknown tool {s.get('tool') if isinstance(s, dict) else s!r}"
        rx = WRITE_INTENT.get(s["tool"])
        if task and rx and not rx.search(task):
            return f"{s['tool']} was not asked for"
        args = {k: v for k, v in s.get("args", {}).items() if not (isinstance(v, str) and v.startswith("$"))}
        spec = TOOLS[s["tool"]].schema
        errs = validate(args, {**spec, "required": [k for k in spec.get("required", []) if k in args]})
        if errs:
            return f"{s['tool']}: {errs[0]}"
    return None


def llm_plan(task: str, visitor: str) -> tuple[list[dict], str]:
    sig = "; ".join(f"{t.name}({','.join(t.schema['properties'])})" for t in TOOLS.values())
    system = (
        'Reply with JSON only: {"steps":[{"tool":"name","args":{}}]}. Tools: '
        + sig
        + '. Channels are written without #. For email replies use to="$from", subject="$subject", body="$draft"; for posts text="$draft".'
    )
    text, label = llm.chat(system, task, visitor, 150)
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise llm.GatewayError("model reply held no JSON")
    try:
        steps = json.loads(m.group(0)).get("steps")
    except ValueError as e:
        raise llm.GatewayError("model reply was not valid JSON") from e
    for st in steps if isinstance(steps, list) else []:
        a = st.get("args") if isinstance(st, dict) else None
        if isinstance(a, dict):
            if isinstance(a.get("channel"), str):
                a["channel"] = a["channel"].lstrip("#")
            for k in ("text", "body"):
                if k in a and st.get("tool") in ("slack_post", "gmail_send"):
                    a[k] = "$draft"
    bad = validate_plan(steps, task)
    if bad:
        raise llm.GatewayError(f"plan rejected by validator: {bad}")
    return steps, label


def make_plan(task: str, mode: str, visitor: str = "") -> tuple[list[dict], str]:
    if mode == "gateway":
        try:
            steps, label = llm_plan(task, visitor)
            return steps, f"model ({label}), validated by code"
        except llm.GatewayError as e:
            return rules_plan(task), f"rules (model plan not used: {e})"
    return rules_plan(task), "rules (offline)"


def narrate(task: str, facts: list[str], ids: set[str], mode: str, visitor: str = "") -> tuple[str, str]:
    """Draft text. Code checks the model only cites ids it was shown; otherwise the template wins."""
    template = " ".join(facts) if facts else "No matching records found."
    if mode != "gateway" or not facts:
        return template, "template (offline)"
    try:
        text, label = llm.chat(
            "Write a 2 sentence plain status update for a team. Use only the facts given. No greetings.",
            "Facts:\n" + "\n".join(facts),
            visitor,
            80,
        )
    except llm.GatewayError as e:
        return template, f"template (model not used: {e})"
    cited = set(ws.ID_RE.findall(text))
    if not cited <= ids or len(text) > 500:
        return template, "template (model draft cited ids it was not shown)"
    return text.strip(), f"model ({label}), citations checked"
