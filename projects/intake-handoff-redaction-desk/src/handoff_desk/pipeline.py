from __future__ import annotations

import json
import time

from . import clinical, llm, redact, ticket


def run(note: str, use_model: bool, visitor: str = "") -> dict:
    started = time.monotonic()
    # Clinical sentences are removed first, then identifiers masked in what remains.
    ops_text, withheld = clinical.split(note)
    masked, spans = redact.mask(ops_text)
    crisis = clinical.is_crisis(note)
    fallback = ticket.rules(masked)
    result = dict(fallback)
    source, rejected, reply, limit = "offline rules (selected)", [], None, None
    corrected = False
    prompt_chars = 0
    if use_model and not crisis:
        prompt_chars = len(ticket.SYSTEM) + len(masked)
        try:
            reply = llm.chat(ticket.SYSTEM, masked, visitor=visitor, max_tokens=120)
        except llm.LimitReached as e:
            limit = e.limit
        if reply:
            result, rejected = ticket.parse(reply.text, fallback)
            result, corrected = ticket.enforce(result, masked)
            source = llm.source_label(reply, used_fallback=len(rejected) == len(ticket.FIELDS))
        else:
            if limit == "busy":
                source = "offline rules (shared model busy, run again in a minute)"
            elif limit is not None:
                source = "offline rules (visitor model allowance used up)"
            else:
                source = llm.source_label(None)
    elif crisis:
        source = "no model call: crisis language, routed to a clinician"
    outbound = json.dumps(result)
    problems = ticket.gate(note, outbound)
    if crisis:
        problems.insert(0, "crisis language: page the on-call clinician, do not queue for scheduling")
    return {
        "model_saw": masked if use_model and not crisis else "",
        "masked": masked,
        "masked_counts": {k: sum(1 for s in spans if s.kind == k) for k in sorted({s.kind for s in spans})},
        "withheld": withheld,
        "ticket": result,
        "source": source,
        "rejected_fields": rejected,
        "corrected": corrected,
        "blocked": problems,
        "crisis": crisis,
        "tokens_est": (prompt_chars + len(reply.text if reply else "")) // 4 if reply else 0,
        "ms": int((time.monotonic() - started) * 1000),
    }
