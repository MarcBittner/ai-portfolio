"""The built-in stand-in for the model: fixed rules that answer in the Messages API shape, so the demo needs no key."""

import re

from .tools import PURPOSES, caller_lines, numbers

CUES = {"value": r"worth|price|house is", "loan": r"\bloan of\b|\bowe\b|borrow", "income": r"\bmake\b|\bget\b|income|earn", "debts": r"debt", "age": r"years old"}


def extract(transcript: str, latest: bool) -> dict:
    """{field: (value, quote)}. latest=False is version 1: it keeps the first figure it hears."""
    found = {}
    for line in caller_lines(transcript):
        for sentence in re.split(r"(?<=[.?!])\s+", line):
            for purpose, cue in PURPOSES.items():
                if re.search(cue, sentence, re.I) and "purpose" not in found:
                    found["purpose"] = (purpose, sentence)
            for field, cue in CUES.items():
                figures = numbers(sentence)
                if figures and re.search(cue, sentence, re.I) and (latest or field not in found):
                    n = figures[0]
                    found[field] = (int(n) if n == int(n) else n, sentence)
    return found


def stand_in(version: str, invent: bool = False):
    def model(system, messages, tools):
        transcript = messages[0]["content"]
        results = [b for m in messages[1:] if m["role"] == "user" for b in m["content"]]
        calls = [b for m in messages if m["role"] == "assistant" for b in m["content"] if b["type"] == "tool_use"]
        failed = {r["tool_use_id"] for r in results if r.get("is_error")}

        def use(name, args, i=0):
            return {"type": "tool_use", "id": f"toolu_{len(calls) + i + 1:02d}", "name": name, "input": args}

        if not calls:
            found = extract(transcript, latest=version == "v2")
            content = [use("record_fact", {"field": f, "value": v, "quote": q}, i) for i, (f, (v, q)) in enumerate(found.items())]
            if invent:
                said = found.get("income") or next(iter(found.values()), (0, ""))
                content = [b for b in content if b["input"]["field"] != "income"]
                content.append(use("record_fact", {"field": "income", "value": 14500, "quote": said[1]}, len(content)))
                content = [dict(b, id=f"toolu_{i + 1:02d}") for i, b in enumerate(content)]
            return reply(content or [use("check_program", {})])
        last = messages[-1]["content"]
        rejected = [c for c in calls if c["id"] in {r["tool_use_id"] for r in last} & failed and c["name"] == "record_fact"]
        if rejected and invent:
            again = extract(transcript, latest=version == "v2")
            fixes = [use("record_fact", {"field": c["input"]["field"], "value": again[c["input"]["field"]][0], "quote": again[c["input"]["field"]][1]}, i)
                     for i, c in enumerate(rejected) if c["input"]["field"] in again]
            if fixes:
                return reply(fixes)
        checks = [c for c in calls if c["name"] == "check_program"]
        if not checks or (checks[-1]["id"] in failed and len(checks) < 2):
            return reply([use("check_program", {})])
        if not any(c["name"] == "submit_note" for c in calls):
            return reply([use("submit_note", {})])
        return {"role": "assistant", "content": [{"type": "text", "text": "Stopping."}], "stop_reason": "end_turn"}

    def reply(content):
        return {"role": "assistant", "content": content, "stop_reason": "tool_use"}

    return model
