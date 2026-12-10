"""Code writes the reviewer's briefing; the model may reword it, and code checks the rewording.

The model receives match facts only, never file content.
"""

import re

from . import llm
from .pipeline import Job

SYSTEM = (
    "Rewrite this briefing for a human reviewer in two short plain sentences. Keep the listed "
    "item id and every number exactly. Add no advice of your own."
)
# The reviewer may be looking at harmful material: the note must never suggest moving a copy.
UNSAFE_WORDS = re.compile(r"\b(upload|share|send|forward|download|email|copy it|delete)\b", re.I)
VERDICT_WORDS = re.compile(
    r"\b(confirm(ed|s)?|reject(ed|s)?|approve[ds]?|dismiss(ed)?|safe to|definitely|certainly|"
    r"is illegal|guilty)\b",
    re.I,
)


def check(text: str, source: str, known: str) -> str | None:
    if not text.strip():
        return "empty reply"
    if len(text) > 600:
        return "reply too long"
    if VERDICT_WORDS.search(text):
        return "it recommended a decision"
    if UNSAFE_WORDS.search(text):
        return "it suggested moving or removing the file"
    if known not in text:
        return "it dropped the listed item id"
    allowed = set(re.findall(r"\d+", source))
    extra = [n for n in re.findall(r"\d+", text) if n not in allowed]
    if extra:
        return f"it stated a number not in the facts ({extra[0]})"
    return None


def template(job: Job) -> str:
    r = job.result
    if r["kind"] == "exact":
        first = f"The file hash is identical to listed item {r['known']} ({r['category']})."
        second = "Check that the listed item's category is still current."
    else:
        first = (f"The image hash differs from listed item {r['known']} ({r['category']}) in "
                 f"{r['distance']} of 64 bits; the likely-match limit is 10.")
        second = "Compare the two side by side, because the file itself is not an exact copy."
    return f"{first} {second}"


def brief(job: Job, visitor: str = "") -> dict:
    draft = template(job)
    try:
        reply = llm.chat(SYSTEM, draft, max_tokens=90, visitor=visitor)
    except llm.Unavailable as e:
        return {"text": draft, "source": f"rule-based note (model unavailable: {e})"}
    problem = check(reply.text, draft, job.result["known"])
    if problem:
        return {"text": draft,
                "source": f"rule-based note (reply from {reply.model} refused: {problem})"}
    size = "small fallback model" if reply.tier == "fallback" else "free hosted model"
    return {"text": reply.text.strip(),
            "source": f"model rewording, checked by code ({size}: {reply.model})"}
