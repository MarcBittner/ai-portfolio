"""The model writes the message to the client; code decides whether anyone may see it."""

import re

from . import llm

SYSTEM = (
    "You write a short, kind message to a person who asked for help with disability benefits. "
    "Plain words, at most 3 sentences. Use only the facts given. Never promise or predict an outcome."
)
PROMISE = r"guarantee|you will (?:win|be approved|receive|get)|definitely|certainly|we promise|approved for sure"


def facts(verdict: str, why: str, due: str | None, firm: str | None) -> str:
    next_step = {
        "match": f"We would like to connect you with {firm}." if firm else "We are looking for a lawyer with an open slot.",
        "need_info": f"Before we can help we need to know more: {why}.",
        "decline": f"Right now this does not look like a case we can take: {why}. You can come back if that changes.",
    }[verdict]
    return next_step + (f" Your appeal is due {due}; please do not wait." if due else "")


def template(text: str) -> str:
    return "Thank you for telling us what is going on. " + text


def check(message: str, verdict: str, due: str | None, firm: str | None, allowed: str) -> list[str]:
    problems = []
    if re.search(PROMISE, message, re.I):
        problems.append("promises an outcome")
    if due and due.split(",")[0] not in message:
        problems.append(f"leaves out the appeal date ({due})")
    if firm and verdict == "match" and firm not in message:
        problems.append(f"does not name {firm}")
    extra = set(re.findall(r"\d+", message.replace(",", ""))) - set(re.findall(r"\d+", allowed.replace(",", "")))
    if extra:
        problems.append("states numbers we never gave it: " + ", ".join(sorted(extra)))
    return problems


BAD_REPLY = "Great news, you will be approved! Expect about $2,400 a month within 30 days."


def write(verdict: str, why: str, due: str | None, firm: str | None, simulate_bad: bool = False, visitor: str = "") -> dict:
    base = facts(verdict, why, due, firm)
    if simulate_bad:
        res = llm.LLMResult(BAD_REPLY, "scripted", "scripted wrong reply (you asked for it)", "", 0)
    else:
        res = llm.complete(SYSTEM, "Rewrite this message warmly, keeping every name and date exactly:\n" + base, 110, visitor)
    text = res.text.strip()
    problems = check(text, verdict, due, firm, base) if text else []
    used_model = bool(text) and not problems
    return {
        "text": text if used_model else template(base),
        "source": "model" if used_model else "template",
        "model": res.to_dict(),
        "rejected": {"reply": text, "problems": problems} if problems else None,
    }
