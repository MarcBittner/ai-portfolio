"""The support reply. Code writes the facts; a model may reword them and is rejected if it adds a number."""

import re

from cachewhy import llm

SYSTEM = ("You are a support engineer at a build service. Rewrite the notes as a short, kind reply to the "
          "customer, at most 5 sentences. Keep every number exactly. Add no new numbers, commands or promises.")


def mmss(s: int) -> str:
    return f"{s // 60} min {s % 60} s" if s >= 60 else f"{s} s"


def template(report: dict) -> str:
    first = report["first_miss"]
    if not first:
        return "Every step was served from cache for this commit, so there is nothing to fix in the Dockerfile."
    start = f"The cache stops at line {first['line']} ({first['text']}) because {first['why']}."
    if not report["fixes"]:
        return (f"{start} That is the cache working as intended: the inputs really did change, so those steps have "
                "to run again. I would not change your Dockerfile for this.")
    changes = " ".join(f"{i}. {f['title']}." for i, f in enumerate(report["fixes"], 1))
    return (f"{start} The fix: {changes} Replaying the same commit with the fix takes the estimated build from "
            f"{mmss(report['seconds_before'])} to {mmss(report['seconds_after'])}.")


def check(text: str, facts: str) -> str | None:
    allowed = set(re.findall(r"\d+", facts))
    extra = [n for n in re.findall(r"\d+", text) if n not in allowed]
    if extra:
        return f"it states a number that is not in the analysis: {extra[0]}"
    if len(text.split()) > 160:
        return "it is too long for a support reply"
    return None


def write(report: dict, message: str, use_model: bool, visitor: str = "") -> dict:
    facts = template(report)
    if not use_model:
        return {"text": facts, "source": "template", "note": "written by code from the analysis"}
    got = llm.chat(SYSTEM, f"Customer wrote: {message}\nNotes: {facts}", visitor, max_tokens=220)
    if not got:
        return {"text": facts, "source": "template", "note": f"model unavailable ({llm.last_error}); template shown"}
    problem = check(got["text"], facts + message)
    if problem:
        return {"text": facts, "source": "template", "rejected": got["text"],
                "note": f"model draft rejected because {problem}; template shown"}
    return {"text": got["text"], "source": "model", "note": f"reworded by model ({got['label'] or got['tier']}); "
            "its numbers were checked against the analysis"}
