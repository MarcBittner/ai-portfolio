"""Prints the gateway requests the guided path makes, one JSON object per line, in the format
of projects/llm-gateway/prewarm.jsonl. Identical text means the gateway serves them from cache."""

from __future__ import annotations

import json

from vsearch_agent import customers, diagnose, narrate


def lines() -> list[dict]:
    out = []
    for kind in customers.KINDS:
        cust = customers.customer(kind, 0)
        a = diagnose.analyze(cust)
        for system, prompt, n in [(narrate.TRIAGE_SYSTEM, cust["message"], 8),
                                  (narrate.REPLY_SYSTEM, narrate.facts(a), 110)]:
            out.append({"messages": [{"role": "system", "content": system},
                                     {"role": "user", "content": prompt}],
                        "model": None, "max_tokens": n})
    return out


if __name__ == "__main__":
    for item in lines():
        print(json.dumps(item))
