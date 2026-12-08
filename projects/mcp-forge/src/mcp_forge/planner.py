"""Deterministic offline planner: picks tools by keyword, no model, no network.

The task is split into an instruction (first line, or text before the first colon)
and a payload (the rest). Keywords are matched on the instruction only, so words
inside the payload cannot select tools. Tool arguments are built from earlier
results, e.g. the scan runs on the redacted text and the grade uses the extracted
total.
"""

import json
import re

from mcp_forge.models import ToolCall, Turn

_KEYWORDS = {
    "redact_pii": r"redact|\bpii\b|\bmask|anonymi[sz]e|scrub",
    "scan_prompt": r"inject|\bscan|jailbreak|guard|firewall|\bcheck\b",
    "extract_fields": r"extract|invoice|\bfields?\b|\bparse",
    "score_answer": r"\bgrade|\bscore|\bf1\b|evaluate|against",
}
_REFERENCE = re.compile(r"""against\s+(?:"([^"]+)"|'([^']+)'|(\S+))""", re.IGNORECASE)


def split_task(task: str) -> tuple[str, str]:
    if "\n" in task:
        head, _, rest = task.partition("\n")
        return head.strip(), rest.strip() or head.strip()
    if ":" in task:
        head, _, rest = task.partition(":")
        return head.strip(), rest.strip() or head.strip()
    return task.strip(), task.strip()


def plan_tools(task: str) -> list[str]:
    instruction, _ = split_task(task)
    hits = []
    for name, pattern in _KEYWORDS.items():
        m = re.search(pattern, instruction, re.IGNORECASE)
        if m:
            hits.append((m.start(), name))
    return [name for _, name in sorted(hits)]


def _done(messages: list[dict]) -> list[tuple[str, dict]]:
    results = []
    for m in messages:
        if m["role"] == "tool":
            try:
                results.append((m["name"], json.loads(m["content"])))
            except ValueError:
                results.append((m["name"], {}))
    return results


def _last(results: list[tuple[str, dict]], name: str) -> dict | None:
    for n, r in reversed(results):
        if n == name:
            return r
    return None


def _reference(task: str) -> str:
    m = _REFERENCE.search(split_task(task)[0])
    if not m:
        return ""
    return next(g for g in m.groups() if g).rstrip(".,;!?")


def _prediction(results: list[tuple[str, dict]], payload: str) -> str:
    extracted = _last(results, "extract_fields")
    if not extracted:
        return payload
    fields = [f for f in extracted.get("fields", []) if f.get("found")]
    pick = next((f for f in fields if f["name"] == "total"), None)
    pick = pick or (fields[0] if fields else None)
    return pick["value"] if pick else ""


def _args(name: str, task: str, results: list[tuple[str, dict]]) -> dict:
    instruction, payload = split_task(task)
    if name == "redact_pii":
        return {"text": payload}
    if name == "scan_prompt":
        redacted = _last(results, "redact_pii")
        return {"text": redacted["redacted"] if redacted else payload,
                "direction": "input"}
    if name == "extract_fields":
        return {"text": payload, "schema": "invoice"}
    metric = "exact_match" if re.search(r"exact", instruction, re.I) else "token_f1"
    return {"prediction": _prediction(results, payload),
            "reference": _reference(task), "metric": metric}


def _summary(results: list[tuple[str, dict]]) -> str:
    if not results:
        return ("No tool matched this task. Try asking to redact PII, scan a prompt "
                "for injection, extract invoice fields, or grade an answer.")
    lines = []
    for name, r in results:
        if name == "redact_pii":
            counts = ", ".join(f"{k}:{v}" for k, v in r.get("counts", {}).items())
            lines.append(f"Redacted {r.get('total', 0)} sensitive span(s)"
                         + (f" ({counts})." if counts else "."))
        elif name == "scan_prompt":
            cats = ", ".join(r.get("counts", {})) or "none"
            lines.append(f"Prompt scan verdict: {r.get('verdict')} "
                         f"(score {r.get('score')}, categories: {cats}).")
        elif name == "extract_fields":
            total = next((f for f in r.get("fields", [])
                          if f["name"] == "total" and f["found"]), None)
            lines.append(f"Extracted {r.get('found_count', 0)} invoice field(s)"
                         + (f"; total = {total['value']}." if total else "."))
        elif name == "score_answer":
            lines.append(f"{r.get('metric')} = {r.get('score')} ({r.get('verdict')}).")
    return " ".join(lines)


def next_turn(task: str, messages: list[dict], tool_names: list[str]) -> Turn:
    results = _done(messages)
    order = [n for n in plan_tools(task) if n in tool_names]
    if len(results) < len(order):
        name = order[len(results)]
        thought = (f"Step {len(results) + 1} of {len(order)}: the task calls for "
                   f"{name}.")
        call = ToolCall(f"offline-{len(results) + 1}", name, _args(name, task, results))
        return Turn(thought, [call], "offline", "rule-planner")
    return Turn(_summary(results), [], "offline", "rule-planner")
