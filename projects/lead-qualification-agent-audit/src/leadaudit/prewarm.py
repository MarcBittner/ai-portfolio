"""Prints the gateway requests the guided path makes, in the format of projects/llm-gateway/prewarm.jsonl.
Identical text means the gateway serves them from cache."""

from __future__ import annotations

import json

from leadaudit import agent, leads
from leadaudit import text as T


def lines() -> list[dict]:
    seen, out = set(), []
    for lead in leads.all_leads():
        if not lead["guided"] or lead["fault"] == "provider_outage":
            continue
        for sent in (lead["text"][:1200], T.redact(lead["text"][:1200])[0]):
            if sent not in seen:
                seen.add(sent)
                out.append({"messages": [{"role": "system", "content": agent.SYSTEM},
                                         {"role": "user", "content": sent}], "model": None, "max_tokens": 100})
    return out


if __name__ == "__main__":
    for item in lines():
        print(json.dumps(item))
