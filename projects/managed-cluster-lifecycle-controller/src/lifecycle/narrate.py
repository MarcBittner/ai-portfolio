"""Model briefing for the approver. Code owns risk, approvers and every number; a model text that states a
risk level, an approval or a number the plan does not contain is discarded."""

import re

from lifecycle import llm

SYSTEM = ("You brief an on-call engineer about a proposed cluster change in two short plain sentences. "
          "Say what could go wrong. Do not state a risk level or say it is approved. Use only the facts given.")
BANNED = re.compile(r"\b(low|medium|high|critical)[- ]risk\b|\brisk (is|level)\b|\bapproved?\b|\bsafe to\b", re.I)


def brief(prop: dict, visitor: str = "") -> dict:
    ch, plan = prop["change"], prop["plan"] or {}
    facts = f"{ch['kind']} {ch['cluster']}"
    for k in ("version", "pool", "size"):
        if k in ch:
            facts += f" {ch[k]}"
    if plan:
        facts += (f"; {plan['ticks']} reconcile steps; up to {plan['peak_extra_hosts']} extra hosts at peak; "
                  f"{'would block on ' + plan['would_block'] if plan['would_block'] else 'no block expected'}")
    template = {"text": f"Dry run of the real controller: {facts}.", "source": "template", "tier": "offline",
                "label": "deterministic text from the dry run; no model used"}
    got = llm.chat(SYSTEM, facts, visitor, max_tokens=60)
    if not got or not got["text"] or len(got["text"]) > 500:
        return template
    extra = set(re.findall(r"\d+", got["text"])) - set(re.findall(r"\d+", facts))
    if BANNED.search(got["text"]) or extra:
        return {**template, "label": "model answer discarded (it stated a risk, an approval or a number not in the "
                                     "plan); template shown"}
    return {"text": got["text"], "source": "model", "tier": got["tier"], "label": got["label"] or got["tier"],
            "model": got["model"], "ms": got["ms"]}
