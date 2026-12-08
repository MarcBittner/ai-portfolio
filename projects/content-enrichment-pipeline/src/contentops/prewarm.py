"""Print the gateway requests the guided path makes, as prewarm.jsonl lines (llm-gateway/prewarm.jsonl)."""

import json

from . import enrich, llm
from .data import SEED


def lines() -> list[dict]:
    out = []
    for doc in SEED.values():
        text = enrich._article_text(doc)
        out.append((llm.SUMMARY_SYSTEM, text[:900], 60))
        if not enrich.rule_tags(text):
            out.append((llm.TAG_SYSTEM, text[:700], 6))
    return [{"model": None, "messages": [{"role": "system", "content": s}, {"role": "user", "content": u}],
             "max_tokens": m, "temperature": 0} for s, u, m in out]


if __name__ == "__main__":
    for rec in lines():
        print(json.dumps(rec))
