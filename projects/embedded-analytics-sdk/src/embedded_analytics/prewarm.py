"""Prints the gateway requests the guided path makes, as prewarm.jsonl lines, so the shared
gateway can answer them from its cache. Pipe into projects/llm-gateway/prewarm.jsonl."""

from __future__ import annotations

import json
import sys

from embedded_analytics import ai, planner
from embedded_analytics.engine import execute
from embedded_analytics.static_guide import GUIDE_QUESTIONS


def lines() -> list[dict]:
    out = []

    def add(system: str, prompt: str, max_tokens: int):
        out.append({"model": None, "max_tokens": max_tokens, "temperature": 0,
                    "messages": [{"role": "system", "content": system},
                                 {"role": "user", "content": prompt}]})

    for tenant, questions in (("t_halcyon", GUIDE_QUESTIONS), ("t_brightwire", GUIDE_QUESTIONS[:1])):
        for q in questions:
            p = planner.plan(q)
            if p.kind != "plan":
                continue
            add(ai.PLAN_SYSTEM, q, 90)
            rows, _ = execute(p.spec, tenant)
            add(ai.SUMMARY_SYSTEM, ai.table_text(p.spec, rows), 60)
    return out


if __name__ == "__main__":
    for d in lines():
        sys.stdout.write(json.dumps(d) + "\n")
