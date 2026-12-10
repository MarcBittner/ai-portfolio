"""A language model chooses the next lead. Code runs the query, and the result is graded like any other investigator."""
from __future__ import annotations

import re

from . import evals, llm
from .investigate import investigate

SYSTEM = ("You are a security incident responder. Pick the next lead to search in the logs. "
          "Answer with the number of one lead, or STOP if nothing left matters. Answer with that only.")
MAX_CALLS = 6


def parse_choice(text: str, n: int) -> int | None | bool:
    """Index, None for stop, False for an unusable answer."""
    if re.match(r"\s*stop\b", text, re.I):
        return None
    m = re.match(r"\D{0,12}(\d+)", text)
    if m and 1 <= int(m.group(1)) <= n:
        return int(m.group(1)) - 1
    return False


def run(case: str, visitor: str = "") -> dict:
    calls: list[dict] = []

    def choose(open_leads, found):
        if len(calls) >= MAX_CALLS:
            return 0
        listing = "\n".join(f"{i + 1}. {'credential' if k == 'key' else 'address'} {v} ({w})" for i, (k, v, w) in enumerate(open_leads))
        seen = "\n".join(f"- {e['actor']} {e['action']} from {e['ip']} {'ok' if e['ok'] else 'refused'}" for e in found[-6:]) or "- nothing yet"
        try:
            reply = llm.chat(SYSTEM, f"Found so far:\n{seen}\n\nOpen leads:\n{listing}", visitor, max_tokens=8)
        except llm.LimitReached:
            reply = None
        pick = parse_choice(reply.text, len(open_leads)) if reply else False
        used = pick is not False
        calls.append({"leads": len(open_leads), "answer": reply.text[:40] if reply else "", "by": llm.source_label(reply, bool(reply) and not used)})
        return pick if used else 0

    result = investigate(case, "model", choose)
    return {**result, "calls": calls, "grade": evals.grade(case, result)}
